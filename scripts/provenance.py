"""Polaris_Limerence · offline release manifests, Ed25519 signatures and private-key storage.

No secrets or passwords are read from a project file, process arguments or environment variables.
The tool author credit and a claim of personal authorship of a campus are separate facts.
"""

from __future__ import annotations

import base64
import getpass
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import unicodedata
import uuid

BRAND = "Polaris_Limerence"
TOOL = "campus-studio"
VERSION = "1.0.0"
HOME = Path(__file__).resolve().parents[1]
TRUST = HOME / "assets" / (BRAND + ".pub")
MANIFEST = "CAMPUS-MANIFEST.json"
SIG = MANIFEST + ".sig"
MAGIC = b"CampusStudio-DPAPI-v1\x00"
CONTEXT = b"campus-studio / release-v1\x00"
COPY = f"Campus Studio {VERSION}  ·  {BRAND}"


class Problem(ValueError):
    """An actionable CLI error."""


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode(
        "utf-8"
    )


def reject_duplicates(values):
    out = {}
    for k, v in values:
        if k in out:
            raise Problem(f"JSON 字段重复 {k}")
        out[k] = v
    return out


def read_json(path, limit=32_000_000):
    path = Path(path)
    if path.stat().st_size > limit:
        raise Problem(f"JSON 文件超出限制 {path.name}")

    def refuse(s):
        raise Problem("不接受无效数字 " + s)

    return json.loads(
        path.read_text("utf-8-sig"), object_pairs_hook=reject_duplicates, parse_constant=refuse
    )


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        data = data.encode("utf-8")
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.part")
    try:
        with tmp.open("xb") as f:
            f.write(data)
            f.flush()
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def exclusive(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "wb") as fp:
        fp.write(data)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        while block := f.read(4 * 1024 * 1024):
            h.update(block)
    return h.hexdigest()


def crypto():
    try:
        from cryptography.hazmat.primitives import serialization as ser
        from cryptography.hazmat.primitives.asymmetric import ed25519 as ed
        from cryptography.exceptions import InvalidSignature
    except ImportError as e:
        raise Problem("签名和验签需要在系统 Python 安装 requirements.txt 中的 cryptography。") from e
    return ser, ed, InvalidSignature


def protect(data, decrypt=False):
    """Windows user-scoped DPAPI. No plaintext private key is ever written to disk."""
    if os.name != "nt":
        raise Problem("此密钥仅能由创建时的 Windows 用户在原环境解锁。请使用加密 PEM 备份。")
    import ctypes as c
    from ctypes import wintypes as w

    class Blob(c.Structure):
        _fields_ = [("size", w.DWORD), ("data", c.POINTER(c.c_ubyte))]

    buf = (c.c_ubyte * len(data)).from_buffer_copy(data)
    src = Blob(len(data), buf)
    dst = Blob()
    dll = c.WinDLL("crypt32", use_last_error=True)
    kernel = c.WinDLL("kernel32", use_last_error=True)
    fn = dll.CryptUnprotectData if decrypt else dll.CryptProtectData
    fn.argtypes = [
        c.POINTER(Blob),
        c.c_void_p,
        c.c_void_p,
        c.c_void_p,
        c.c_void_p,
        w.DWORD,
        c.POINTER(Blob),
    ]
    fn.restype = w.BOOL
    kernel.LocalFree.argtypes = [c.c_void_p]
    kernel.LocalFree.restype = c.c_void_p
    try:
        if not fn(c.byref(src), None, None, None, None, 1, c.byref(dst)):
            raise Problem("Windows 无法保护或解锁此私钥。请使用创建密钥的登录账户。")
        return c.string_at(dst.data, dst.size)
    finally:
        c.memset(buf, 0, len(data))
        if dst.data:
            c.memset(dst.data, 0, dst.size)
            kernel.LocalFree(dst.data)


def password(confirm=False):
    if not sys.stdin.isatty():
        raise Problem("请在本机交互终端输入密钥口令。无需将口令发给助手。")
    pw = getpass.getpass("本地密钥口令  ").encode("utf-8")
    if confirm:
        if len(pw) < 12:
            raise Problem("请使用至少 12 字节的独立口令并妥善备份。")
        if pw != getpass.getpass("再次输入口令  ").encode("utf-8"):
            raise Problem("两次口令不一致")
    return pw


def key_location(path, release=None):
    raw = Path(path).expanduser()
    if is_link(raw):
        raise Problem("请直接指定密钥文件路径，勿使用链接。")
    key = raw.resolve()
    roots = [HOME] + ([Path(release).resolve()] if release else [])
    if any(key.is_relative_to(root) for root in roots):
        raise Problem("私钥必须放在 Skill 目录和发布目录之外。")
    return key


def pem(priv):
    ser, _, _ = crypto()
    return priv.private_bytes(
        ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.BestAvailableEncryption(password(True))
    )


def pub_bytes(pub):
    ser, _, _ = crypto()
    return pub.public_bytes(ser.Encoding.PEM, ser.PublicFormat.SubjectPublicKeyInfo)


def fingerprint(pub):
    return hashlib.sha256(pub_bytes(pub)).hexdigest()


def new_key(secret, public, windows=False):
    ser, ed, _ = crypto()
    secret, public = key_location(secret), Path(public).expanduser().resolve()
    if secret == public or secret.exists() or public.exists():
        raise Problem("密钥输出路径已存在或相同，原密钥不会被覆盖。")
    priv = ed.Ed25519PrivateKey.generate()
    if windows:
        raw = priv.private_bytes(ser.Encoding.Raw, ser.PrivateFormat.Raw, ser.NoEncryption())
        data = MAGIC + protect(raw)
    else:
        data = pem(priv)
    exclusive(secret, data)
    exclusive(public, pub_bytes(priv.public_key()))
    return fingerprint(priv.public_key())


def load_secret(path, release=None):
    ser, ed, _ = crypto()
    path = key_location(path, release)
    if path.stat().st_size > 16384:
        raise Problem("签名密钥的格式不正确")
    body = path.read_bytes()
    if body.startswith(MAGIC):
        return ed.Ed25519PrivateKey.from_private_bytes(protect(body[len(MAGIC) :], True))
    if not body.startswith(b"-----BEGIN ENCRYPTED PRIVATE KEY-----"):
        raise Problem("请使用加密 PKCS#8 Ed25519 私钥或用户绑定的 .csk 文件。")
    try:
        priv = ser.load_pem_private_key(body, password=password())
    except (ValueError, TypeError) as e:
        raise Problem("私钥格式或口令错误。") from e
    if not isinstance(priv, ed.Ed25519PrivateKey):
        raise Problem("需要 Ed25519 密钥")
    return priv


def backup_key(path, to):
    secret = load_secret(path)
    exclusive(key_location(to), pem(secret))
    return fingerprint(secret.public_key())


def trusted(path=TRUST):
    ser, ed, _ = crypto()
    key = ser.load_pem_public_key(Path(path).read_bytes())
    if not isinstance(key, ed.Ed25519PublicKey):
        raise Problem("验签需要 Ed25519 公钥")
    return key


def is_link(path):
    try:
        meta = Path(path).lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(meta.st_mode) or bool(
        getattr(meta, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def inventory(folder, source=False):
    """Strict tree scan. A manifest never supplies file paths to open."""
    folder = Path(folder)
    if is_link(folder) or not folder.is_dir():
        raise Problem("发布目录不存在或是链接")
    seen = set()
    records = []

    def visit(root):
        for f in sorted(root.iterdir(), key=lambda v: v.name):
            rel = f.relative_to(folder).as_posix()
            if is_link(f):
                raise Problem("目录中存在符号链接或重解析点 " + rel)
            if source and rel == ".git" and f.is_dir():
                continue
            if rel in (MANIFEST, SIG) and f.is_file():
                continue
            tag = unicodedata.normalize("NFC", rel).casefold()
            if tag in seen:
                raise Problem("存在大小写或字符归一化冲突 " + rel)
            seen.add(tag)
            if f.is_dir():
                if source and f.name in (".venv", "__pycache__", "node_modules"):
                    raise Problem("请将运行环境或缓存移出待发布文件夹 " + rel)
                visit(f)
                continue
            if not f.is_file():
                raise Problem("非常规文件 " + rel)
            if f.suffix.lower() in (
                ".key",
                ".pem",
                ".csk",
                ".pfx",
                ".p12",
                ".blend1",
                ".pyc",
            ) or f.name.startswith(".env"):
                raise Problem("发现私钥、环境文件或缓存，请先移出发布目录 " + rel)
            stamp = f.stat()
            with f.open("rb") as h:
                header = h.read(96)
            if header.startswith(MAGIC) or (header.startswith(b"-----BEGIN ") and b"PRIVATE KEY" in header):
                raise Problem("发布文件夹里可能存在私钥 " + rel)
            sha = digest(f)
            after = f.stat()
            if (stamp.st_size, stamp.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise Problem("计算摘要时文件发生变化 " + rel)
            records.append({"path": rel, "size": stamp.st_size, "sha256": sha})

    visit(folder)
    return records


def seal(folder, key=None, source=False, replace=False):
    root = Path(folder)
    if not (root / ("SKILL.md" if source else "CAMPUS.json")).is_file():
        raise Problem("仅为本工具的交付目录或显式选择的 Skill 目录制作清单。")
    if (root / SIG).exists() and (not replace or not key):
        raise Problem("已有签名，不能改为无签名状态。重新发布请使用新目录。")
    if (root / MANIFEST).exists() and not replace:
        raise Problem("已存在清单。请先验签，或在授权的发布副本使用 --replace。")
    signing = load_secret(key, root) if key else None
    files = inventory(root, source)
    state = {
        "format": "campus-studio/1",
        "type": "skill" if source else "delivery",
        "mark": BRAND,
        "tool_version": VERSION,
        "files": files,
        "signature": "ed25519" if signing else "none",
        "public_key_sha256": fingerprint(signing.public_key()) if signing else None,
    }
    data = canonical(state)
    if signing:
        signature = signing.sign(CONTEXT + data)
        save(root / SIG, base64.b64encode(signature) + b"\n")
    save(root / MANIFEST, data)
    return state


def verified_header(folder, public=TRUST, allow_unsigned=False, expected=None):
    root = Path(folder)
    manifest = root / MANIFEST
    sig = root / SIG
    if is_link(root) or is_link(manifest) or is_link(sig):
        raise Problem("校验入口不能是链接")
    if manifest.stat().st_size > 32_000_000:
        raise Problem("清单体积异常")
    data = manifest.read_bytes()
    state = json.loads(data.decode("utf-8"), object_pairs_hook=reject_duplicates)
    if (
        not isinstance(state, dict)
        or state.get("format") != "campus-studio/1"
        or state.get("mark") != BRAND
    ):
        raise Problem("清单标识或版本不正确")
    if state.get("signature") == "ed25519":
        _, _, invalid = crypto()
        chosen = trusted(public)
        if state.get("public_key_sha256") != fingerprint(chosen):
            raise Problem("受信公钥与清单指纹不匹配")
        if expected and expected.lower() != fingerprint(chosen):
            raise Problem("公钥与独立保存的指纹不匹配")
        if not sig.is_file() or sig.stat().st_size > 1024:
            raise Problem("缺少签名或签名异常")
        try:
            selected = base64.b64decode(sig.read_bytes().strip(), validate=True)
            chosen.verify(selected, CONTEXT + data)
        except (invalid, ValueError) as e:
            raise Problem("签名无效，清单可能被修改。") from e
    elif (
        state.get("signature") != "none"
        or not allow_unsigned
        or sig.exists()
        or state.get("public_key_sha256") is not None
        or expected
    ):
        raise Problem("没有可信签名。仅核对未签名项目的文件摘要时，请显式使用 --allow-unsigned。")
    if state.get("type") not in ("skill", "delivery"):
        raise Problem("清单类型不正确")
    if not isinstance(state.get("files"), list) or not all(
        isinstance(row, dict)
        and isinstance(row.get("path"), str)
        and isinstance(row.get("size"), int)
        and isinstance(row.get("sha256"), str)
        for row in state["files"]
    ):
        raise Problem("清单文件表格式不正确")
    return state


def verify_asset(folder, file, public=TRUST, expected=None):
    """Authenticate one intact asset, even if its local filename changed. Requires a signature."""
    state = verified_header(folder, public, False, expected)
    candidate = Path(file).expanduser()
    if not candidate.is_file() or is_link(candidate):
        raise Problem("请传入需要比对的常规文件")
    before = candidate.stat()
    sha = digest(candidate)
    after = candidate.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise Problem("验签时文件发生变化")
    matches = [
        row["path"] for row in state["files"] if row["size"] == after.st_size and row["sha256"] == sha
    ]
    if not matches:
        raise Problem("此文件与已签名版本中的任何文件都不一致。")
    return matches


def verify(folder, public=TRUST, allow_unsigned=False, expected=None):
    state = verified_header(folder, public, allow_unsigned, expected)
    root = Path(folder)
    source = state.get("type") == "skill"
    actual = inventory(root, source)
    if actual != state.get("files"):
        old = {x["path"]: x for x in state.get("files", [])}
        new = {x["path"]: x for x in actual}
        changed = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
        raise Problem("文件缺失、新增或已变化 " + "，".join(changed[:8]))
    return state

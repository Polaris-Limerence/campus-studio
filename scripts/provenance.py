"""Campus Studio · Polaris_Limerence. File inventory with detached Polirence proofs."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import unicodedata
import uuid

BRAND = "Polaris_Limerence"
TOOL = "campus-studio"
VERSION = "1.1.0"
HOME = Path(__file__).resolve().parents[1]
MANIFEST = "CAMPUS-MANIFEST.json"
SIG = MANIFEST + ".proof.json"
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


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        while block := f.read(4 * 1024 * 1024):
            h.update(block)
    return h.hexdigest()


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
            if (
                f.name.casefold()
                in {
                    ".git",
                    ".ssh",
                    ".aws",
                    "polirence-owner",
                    "backup.age",
                    "recovery.txt",
                    "恢复密钥.txt",
                    "id_ed25519",
                    "id_rsa",
                    "campus-manifest.json.sig",
                }
                or "勿上传" in f.name
            ):
                raise Problem("先移出旧凭证、私密文件或仓库历史，再打包 " + rel)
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
                ".dpapi",
                ".p8",
                ".jks",
                ".keystore",
                ".age",
                ".pfx",
                ".p12",
                ".blend1",
                ".pyc",
            ) or f.name.startswith(".env"):
                raise Problem("发现私钥、环境文件或缓存，请先移出发布目录 " + rel)
            stamp = f.stat()
            with f.open("rb") as h:
                header = h.read(96)
            if header.startswith((b"CampusStudio-DPAPI-", b"AGE-SECRET-KEY-", b"AGE-SECRET-KEY-PQ-")) or (
                header.startswith(b"-----BEGIN ") and b"PRIVATE KEY" in header
            ):
                raise Problem("发布文件夹里可能存在私钥 " + rel)
            sha = digest(f)
            after = f.stat()
            if (stamp.st_size, stamp.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise Problem("计算摘要时文件发生变化 " + rel)
            records.append({"path": rel, "size": stamp.st_size, "sha256": sha})

    visit(folder)
    return records


def seal(folder, vault=None, source=False, replace=False, kit=None):
    from polirence_bridge import PIN, operate

    root = Path(folder)
    if not (root / ("SKILL.md" if source else "CAMPUS.json")).is_file() or is_link(root):
        raise Problem("仅为本工具的交付目录或显式选择的 Skill 目录制作清单。")
    if vault and (
        Path(vault).expanduser().resolve().is_relative_to(root.resolve())
        or root.resolve().is_relative_to(Path(vault).expanduser().resolve())
    ):
        raise Problem("密钥库与发布目录必须分开")
    if (root / SIG).exists() and (not replace or not vault):
        raise Problem("原有签名不能降级为未签名。请在副本中重新签署。")
    if (root / MANIFEST).exists() and not replace:
        raise Problem("已有清单，确认后在发布副本用 --replace 重新签署")
    files = inventory(root, source)
    state = {
        "format": "campus-studio/2",
        "type": "skill" if source else "delivery",
        "mark": BRAND,
        "tool_version": VERSION,
        "files": files,
        "signature": "Polirence-Proof/v1" if vault else "none",
        "public_key_sha256": PIN if vault else None,
    }
    data = canonical(state)
    if not vault:
        save(root / MANIFEST, data)
        return state
    with tempfile.TemporaryDirectory(prefix="campus-proof-") as tmp:
        staged = Path(tmp) / MANIFEST
        proof = Path(tmp) / SIG
        save(staged, data)
        operate("sign", staged, proof, vault=vault, kit=kit, title=COPY + " · " + state["type"])
        if inventory(root, source) != files:
            raise Problem("签名期间发布文件发生变化")
        save(root / SIG, proof.read_bytes())
        save(root / MANIFEST, data)
    return state


def verified_header(folder, allow_unsigned=False, expected=None):
    from polirence_bridge import PIN, verify_proof

    root = Path(folder)
    manifest = root / MANIFEST
    sig = root / SIG
    if (
        any(is_link(p) for p in (root, manifest, sig))
        or not manifest.is_file()
        or manifest.stat().st_size > 32_000_000
    ):
        raise Problem("请提供完整清单，校验入口不能是链接")
    data = manifest.read_bytes()
    state = json.loads(data.decode("utf8"), object_pairs_hook=reject_duplicates)
    if (
        not isinstance(state, dict)
        or state.get("format") != "campus-studio/2"
        or state.get("mark") != BRAND
    ):
        raise Problem("清单标识或版本不匹配。旧版请用 v1.0.0 及其原公钥验证。")
    if state.get("signature") == "Polirence-Proof/v1":
        if state.get("public_key_sha256") != PIN:
            raise Problem("公钥指纹不匹配")
        info = verify_proof(manifest, sig, expected, data=data)
        if info["files"][0]["path"] != MANIFEST:
            raise Problem("凭证未签署此清单")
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


def verify_asset(folder, file, expected=None):
    """Authenticate one intact asset, even if its local filename changed. Requires a signature."""
    state = verified_header(folder, False, expected)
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


def verify(folder, allow_unsigned=False, expected=None):
    state = verified_header(folder, allow_unsigned, expected)
    root = Path(folder)
    source = state.get("type") == "skill"
    actual = inventory(root, source)
    if actual != state.get("files"):
        old = {x["path"]: x for x in state.get("files", [])}
        new = {x["path"]: x for x in actual}
        changed = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
        raise Problem("文件缺失、新增或已变化 " + "，".join(changed[:8]))
    return state

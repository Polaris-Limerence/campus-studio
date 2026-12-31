"""Polirence 1.0 · Polaris_Limerence. Public checks need no signing environment.

Owner operations go exclusively through the pinned, unmodified PolirenceKit CLI.
Only the public card and proof travel with the MIT project. No key export API.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from provenance import BRAND, HOME, Problem, digest, inventory, is_link, reject_duplicates

PUBLIC = HOME / "assets/polirence"
PIN = "935944259d7c00663e975b2f1c47f217e95170c9beaccdf29c9c494c0fbcaafe"
CARD = "da0f6cfa00cc5f3593dc5e5ab81ec6177f9f133eb0e64165d5d1775bf604949f"
RECIPIENT = "cbbe1f8975c877205453f1ad9397ba25e21eb6aeafc14b3681de739520217cd5"
KIT = "PolirenceKit-AI.zip"
KIT_SHA = "fb21e12b141c311c7faf1d681519b8528c7307fc48121e283e28e9816689f596"


def small(path, limit=65536):
    path = Path(path)
    if not path.is_file() or is_link(path) or path.stat().st_size > limit:
        raise Problem("凭证或配套文件缺失、过大或为链接 " + path.name)
    with path.open("rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise Problem("文件过大 " + path.name)
    return data


def un64(data):
    return base64.b64decode(data, validate=True)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity(expected=None):
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
    except ImportError:
        raise Problem("验签请先执行 python scripts/setup_env.py") from None
    raw = small(PUBLIC / "identity.json")
    if sha(raw) != CARD or expected is not None and expected.lower() != PIN:
        raise Problem("Polirence 身份卡或指定公钥指纹不匹配")
    card = json.loads(raw, object_pairs_hook=reject_duplicates)
    pub = un64(card["ed25519"])
    if sha(pub) != PIN or card["key"] != PIN or card["author"] != BRAND:
        raise Problem("Polirence 身份不匹配")
    key = Ed25519PublicKey.from_public_bytes(pub)
    if key != load_pem_public_key(small(PUBLIC / (BRAND + ".pub"))):
        raise Problem("公开验签文件与身份卡不一致")
    recipient = card["recipient"].encode("ascii")
    if sha(recipient) != RECIPIENT or small(PUBLIC / "recipient.txt") != recipient + b"\n":
        raise Problem("Polirence 收件人不匹配")
    try:
        key.verify(small(PUBLIC / "identity.sig"), raw)
    except InvalidSignature:
        raise Problem("Polirence 身份卡签名不正确") from None
    return card, key


def verify_proof(path, proof, expected=None, *, data=None):
    """Verify an exact single-file Polirence proof, never resolve a path from its payload."""
    card, key = identity(expected)
    from cryptography.exceptions import InvalidSignature

    record = json.loads(small(proof, 8 * 1024**2), object_pairs_hook=reject_duplicates)
    if set(record) != {"payload", "signature"}:
        raise Problem("需要 Polirence 签名凭证")
    payload = un64(record["payload"])
    try:
        key.verify(un64(record["signature"]), payload)
    except InvalidSignature:
        raise Problem("Polirence 凭证签名无效") from None
    obj = json.loads(payload, object_pairs_hook=reject_duplicates)
    if (
        obj["format"] != "Polirence-Proof/v1"
        or obj["key"] != PIN
        or obj["author"] != BRAND
        or obj["identity_sha256"] != CARD
        or obj["watermark_zip_sha256"] != card["watermark_zip_sha256"]
        or obj["kind"] != "file"
        or obj["directories"]
        or len(obj["files"]) != 1
    ):
        raise Problem("不是此身份的单文件凭证")
    row = obj["files"][0]
    if data is None:
        path = Path(path)
        if not path.is_file() or is_link(path):
            raise Problem("凭证核对仅接受常规文件")
        size = path.stat().st_size
        checksum = digest(path)
    else:
        size, checksum = len(data), sha(data)
    if size != row["size"] or checksum != row["sha256"]:
        raise Problem("凭证有效，文件内容已变化")
    return obj


def bundle(option=None):
    specific = option or os.environ.get("POLIRENCE_KIT")
    choices = (
        [Path(specific).expanduser()]
        if specific
        else [HOME.parent / KIT, Path.home() / ".campus-studio" / KIT, Path.cwd() / KIT]
    )
    archive = next((p for p in choices if p.is_file()), None)
    if not archive:
        raise Problem("需要原版 PolirenceKit-AI.zip。用 --kit 指定公钥工具包，或放在 Skill 的同级目录。")
    data = small(archive, 24 * 1024**2)
    if sha(data) != KIT_SHA:
        raise Problem("PolirenceKit-AI.zip 与已核准版本不匹配，未执行")
    verify_proof(archive, PUBLIC / (KIT + ".proof.json"), data=data)
    return data


def operate(action, source, target, *, vault=None, kit=None, title=None):
    """Run an allowlisted operation with absolute paths and no shell, prompts or auto-discovery of vaults."""
    if action not in {"encrypt", "decrypt", "sign"}:
        raise Problem("不支持的 Polirence 操作")
    src = Path(source).expanduser().absolute()
    dest = Path(target).expanduser().absolute()
    if not src.exists() or is_link(src) or not (src.is_dir() or src.is_file()):
        raise Problem("请选择普通文件或文件夹")
    if os.path.lexists(dest) or dest.resolve().is_relative_to(src.resolve()):
        raise Problem("请指定源目录之外的新文件，不覆盖原件")
    if (
        any(name.casefold() == "polirence-owner" for name in src.parts)
        or src.suffix.casefold() in {".dpapi", ".csk", ".key", ".pem", ".pfx", ".p12", ".keystore"}
        or src.name.casefold() in {"backup.age", "recovery.txt", "恢复密钥.txt", "id_rsa", "id_ed25519"}
    ):
        raise Problem("密钥库、恢复材料和私钥不得作为作品输入")
    if src.is_dir():
        if action != "encrypt":
            raise Problem("此操作仅接受单个文件")
        inventory(src)
    if action == "encrypt":
        if (
            vault
            or dest.suffix.lower() != ".age"
            or (src.is_dir() and not dest.name.lower().endswith(".zip.age"))
        ):
            raise Problem("公钥加密不使用密钥库。文件输出 .age，文件夹输出 .zip.age。")
    if action == "decrypt" and src.suffix.lower() != ".age":
        raise Problem("解密输入须为 .age")
    if dest.suffix.casefold() in {".dpapi", ".csk", ".pem", ".key", ".pfx"} or any(
        name.casefold() == "polirence-owner" for name in dest.parts
    ):
        raise Problem("请将作品保存到本机密钥库之外")
    if action == "sign" and not dest.name.endswith(".proof.json"):
        raise Problem("凭证文件名须以 .proof.json 结尾")
    opts = [action, str(src), "--out", str(dest)]
    if action in {"sign", "decrypt"}:
        if not vault:
            raise Problem("该操作需要显式指定所有者本机 --vault 路径")
        path = Path(vault).expanduser()
        if is_link(path) or not path.is_dir() or path.resolve().is_relative_to(HOME):
            raise Problem("请指定 Skill 目录以外的本机密钥库")
        if src.resolve().is_relative_to(path.resolve()) or dest.resolve().is_relative_to(path.resolve()):
            raise Problem("作品和输出不能位于密钥库内")
        opts.extend(["--vault", str(path.resolve())])
    if title and action == "sign":
        opts.extend(["--title", title])
    data = bundle(kit)
    with tempfile.TemporaryDirectory(prefix="campus-polirence-") as tmp:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            # Only this exact signed archive is eligible. Never run scripts in an input project.
            for item in archive.infolist():
                if not item.filename.startswith("PolirenceKit/") or ".." in Path(item.filename).parts:
                    raise Problem("工具包结构不正确")
            archive.extractall(tmp)
        package = Path(tmp) / "PolirenceKit"
        if os.name != "nt":
            for binary in ("age", "age-keygen"):
                (package / "bin" / binary).chmod(0o700)
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", str(package / "polirence.py"), *opts],
            cwd=tmp,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf8",
            errors="replace",
        )
        if result.returncode or not dest.is_file():
            raise Problem("Polirence 未完成操作。" + result.stdout.strip()[-350:])
    if action == "sign":
        verify_proof(src, dest)
    if action == "encrypt":
        with dest.open("rb") as f:
            if f.readline(32) != b"age-encryption.org/v1\n":
                raise Problem("未得到有效的 age 文件头")
    return dest

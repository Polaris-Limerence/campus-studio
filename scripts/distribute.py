"""Package verified release trees; never include a parent folder, key or .git · Polaris_Limerence."""

from __future__ import annotations

import hashlib
from pathlib import Path
import tempfile
import zipfile

from campus_core import output_path
from provenance import COPY, MANIFEST, SIG, TRUST, Problem, verify, is_link


def package(folder, output, public=TRUST, expected=None, allow_unsigned=False):
    root = Path(folder).expanduser()
    if is_link(root):
        raise Problem("打包入口不能是链接")
    root = root.resolve()
    if not root.name or root.name in (".", "..") or "\\" in root.name:
        raise Problem("请选择独立且有名字的目录")
    if Path(output).expanduser().resolve().is_relative_to(root):
        raise Problem("请将 ZIP 放在待发布目录外")
    if Path(output).suffix.lower() != ".zip":
        raise Problem("打包文件名须以 .zip 结尾")
    target = output_path(output)
    state = verify(root, public=public, expected=expected, allow_unsigned=allow_unsigned)
    header = (root / MANIFEST).read_bytes()
    signed = state["signature"] == "ed25519"
    extra = {MANIFEST: header}
    if signed:
        extra[SIG] = (root / SIG).read_bytes()
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".campus-zip-") as tmp:
        temp = Path(tmp) / "release.zip"
        with zipfile.ZipFile(temp, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            archive.comment = COPY.encode("utf8")
            for name, body in extra.items():
                archive.writestr(root.name + "/" + name, body)
            for record in state["files"]:
                path = root / record["path"]
                if (
                    not path.resolve().is_relative_to(root)
                    or is_link(path)
                    or path.stat().st_size != record["size"]
                ):
                    raise Problem("打包时文件发生变化 " + record["path"])
                # Compressed media are already small. Stream large Blender files without recompression.
                kind = (
                    zipfile.ZIP_STORED
                    if path.suffix.lower() in (".blend", ".jpg", ".mp4", ".png")
                    else zipfile.ZIP_DEFLATED
                )
                archive.write(path, root.name + "/" + record["path"], compress_type=kind)
        with zipfile.ZipFile(temp) as check:
            for name, body in extra.items():
                if check.read(root.name + "/" + name) != body or (root / name).read_bytes() != body:
                    raise Problem("打包时清单或签名已变化")
            for record in state["files"]:
                sha = hashlib.sha256()
                with check.open(root.name + "/" + record["path"]) as f:
                    for block in iter(lambda: f.read(1024 * 1024), b""):
                        sha.update(block)
                if sha.hexdigest() != record["sha256"]:
                    raise Problem("ZIP 摘要复核失败 " + record["path"])
        verify(root, public=public, expected=expected, allow_unsigned=allow_unsigned)
        if target.exists() or target.is_symlink():
            raise Problem("目标已存在 " + str(target))
        temp.rename(target)
    return target

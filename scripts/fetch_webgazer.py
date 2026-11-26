"""Download WebGazer.js (GPL-3.0) into frontend/vendor/webgazer/.

The files are not committed to git (about 19 MB). The tarball is checked
against the SHA-512 integrity hash published on the npm registry.

    python scripts/fetch_webgazer.py
"""
from __future__ import annotations

import base64
import hashlib
import io
import shutil
import tarfile
import urllib.request
from pathlib import Path

VERSION = "3.5.3"
URL = f"https://registry.npmjs.org/webgazer/-/webgazer-{VERSION}.tgz"
INTEGRITY = "sha512-i6P97fWeixASmHWrJxgLUICugqV6qljIafi2ne6p0WYXAuldpwoaFRkedKFcu/qm95d128gdUxhOr336estXOw=="
DEST = Path(__file__).resolve().parents[1] / "frontend" / "vendor" / "webgazer"

KEEP_PREFIXES = ("package/dist/webgazer.js", "package/dist/mediapipe/", "package/LICENSE.md")


def main() -> None:
    with urllib.request.urlopen(URL, timeout=60) as resp:  # noqa: S310 - fixed https URL
        data = resp.read()
    digest = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
    if digest != INTEGRITY:
        raise SystemExit(f"integrity mismatch for {URL}")

    if DEST.exists():
        shutil.rmtree(DEST)
    DEST.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for m in tar.getmembers():
            if not m.isfile() or not m.name.startswith(KEEP_PREFIXES) or m.name.endswith(".map"):
                continue
            rel = Path(m.name).relative_to("package")
            if rel.parts[0] == "dist":
                rel = Path(*rel.parts[1:])
            target = (DEST / rel).resolve()
            if DEST.resolve() not in target.parents:
                raise SystemExit(f"unsafe path in archive: {m.name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(tar.extractfile(m).read())
    print(f"WebGazer {VERSION} installed in frontend/vendor/webgazer/")


if __name__ == "__main__":
    main()

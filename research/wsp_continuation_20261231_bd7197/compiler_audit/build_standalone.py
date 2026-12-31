"""Package the pinned public source subset and audit into one offline runner."""

from __future__ import annotations

import base64
import hashlib
import io
import textwrap
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = [
    "source_manifest.json",
    "reproduce_compiler_boundary.py",
    "official/LICENSE",
    "official/wsp_compiler/_validation.py",
    "official/wsp_compiler/mlp_backend.py",
    "official/wsp_compiler/python_mlp.py",
]


def main():
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in FILES:
            entry = zipfile.ZipInfo(name, date_time=(2026, 12, 31, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, (ROOT / name).read_bytes())
    payload = memory.getvalue()
    digest = hashlib.sha256(payload).hexdigest()
    encoded = "\n".join(textwrap.wrap(base64.b64encode(payload).decode(), 100))
    prefix = '''"""Offline WSP compiler audit: requires installed numpy and torch, no network.

Embedded sources are fixed to ahmedehabb/wsp-compiler commit
90f9f4aa60c087e9e13657a148a26fc40fb9c918, with upstream license and Git blob checks.
This is a small method audit, not a paper-wide or HeptaTrader benchmark.
Usage: python run_compiler_audit_standalone.py --output-dir /tmp/wsp_audit
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import runpy
import zipfile
from pathlib import Path

PAYLOAD_SHA256 = "DIGEST_PLACEHOLDER"
PAYLOAD_BASE64 = """
PAYLOAD_PLACEHOLDER
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="wsp_compiler_audit_output")
    args = parser.parse_args()
    destination = Path(args.output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    payload = base64.b64decode(PAYLOAD_BASE64)
    if hashlib.sha256(payload).hexdigest() != PAYLOAD_SHA256:
        raise RuntimeError("Embedded audit payload digest mismatch")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        for item in archive.infolist():
            target = (destination / item.filename).resolve()
            if destination not in target.parents:
                raise RuntimeError("Invalid embedded archive path")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(item))
    runpy.run_path(str(destination / "reproduce_compiler_boundary.py"), run_name="__main__")


if __name__ == "__main__":
    main()
'''
    program = prefix.replace("DIGEST_PLACEHOLDER", digest).replace("PAYLOAD_PLACEHOLDER", encoded)
    target = ROOT / "run_compiler_audit_standalone.py"
    target.write_text(program)
    print(f"{target} ({target.stat().st_size} bytes; embedded zip sha256={digest})")


if __name__ == "__main__":
    main()

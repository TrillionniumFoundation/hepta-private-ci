"""Read the pinned R17 packages without editing or replacing their files."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

DIRECT_MANIFEST = "ed73d142b31cbc882d639dbeabc4e4ebe7a0f18e3b6f054df92e777386298cd4"
PROTOCOL = "21312339af25ae931390dfd2ff128585135dbf01b7999702fcc73b2c1c22036f"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(fast, direct):
    fast, direct = fast.resolve(), direct.resolve()
    require(sha(Path(__file__).with_name("PROTOCOL.md")) == PROTOCOL, "protocol identity")
    manifest_path = direct / "FROZEN_DIRECT.json"
    require(sha(manifest_path) == DIRECT_MANIFEST, "Direct manifest identity")
    manifest = json.loads(manifest_path.read_text())
    for name, digest in manifest["files"].items():
        prefix, relative = name.split("/", 1)
        require(prefix in ("fast", "direct"), "unexpected source prefix")
        require(sha((fast if prefix == "fast" else direct) / relative) == digest,
                "frozen source identity: " + name)
    sys.path.insert(0, str(fast))
    from references import import_checked
    runner = import_checked("r18_pinned_direct_runner", direct / "run.py")
    loaded = runner.load(SimpleNamespace(fast=fast))
    direct_module = import_checked("r18_pinned_direct_guard", direct / "direct_guard.py")
    return loaded, direct_module

"""Replay frozen HCSN evidence after one byte-preserving status-file rename.

The document gate and historical verifiers remain unchanged. Only the exact
retired status path resolves to its new physical location during this replay.
"""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EDITING = "research/hcsn_continuation_20261228/editing"
TOOLS = "tools/hcsn/editing_continuation_20261228"
OLD_STATUS = f"{EDITING}/results/pocket4_v1/QUALIFICATION_STATUS.json"
NEW_STATUS = f"{EDITING}/results/pocket4_v1/NATIVE_JOB_STATUS.json"
STATUS_BYTES = 732
STATUS_SHA256 = "341dab5a675954d781987cc0b559a0bf7fdef1184a4ea801dfef487a98337a99"
VERIFIERS = {
    "editing": (
        f"{TOOLS}/verify_collection.py",
        "07200282ce358235f79161d78caf7ae22fc73d2f23031545543407c18e2e18f2",
    ),
    "native": (
        f"{EDITING}/native_bridge/verify_native_collection.py",
        "5ada816628c25115fa228ca8f46c38a448b3bdb5239210c387bad04da07f5801",
    ),
}


def check_status(raw):
    if len(raw) != STATUS_BYTES or hashlib.sha256(raw).hexdigest() != STATUS_SHA256:
        raise ValueError("saved status identity changed")


def evidence_view(root):
    """Resolve one historical path while retaining all ordinary path behavior."""
    root = Path(root).resolve()
    old, new = root / OLD_STATUS, root / NEW_STATUS
    if old.exists() or old.is_symlink():
        raise ValueError("legacy status path still exists")
    check_status(new.read_bytes())

    class EvidencePath(type(root)):
        def __truediv__(self, child):
            path = super().__truediv__(child)
            return type(self)(new) if path == old else path

        def read_bytes(self):
            raw = super().read_bytes()
            if self == new:
                check_status(raw)
            return raw

    return EvidencePath(root)


def verify(scope, root=ROOT):
    view = evidence_view(root)
    source, expected = VERIFIERS[scope]
    source_path = Path(root) / source
    if hashlib.sha256(source_path.read_bytes()).hexdigest() != expected:
        raise ValueError("frozen verifier identity changed")
    spec = importlib.util.spec_from_file_location("hepta_frozen_" + scope, source_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ROOT = view
    if scope == "editing":
        module.HERE = view / TOOLS
        module.DIRECT = view / "tools/hcsn/direct_stem_20261227"
        module.RESULTS = view / EDITING / "results"
        verification = module.verify()
    else:
        module.HERE = view / EDITING / "native_bridge"
        verification = {
            "schema": "hepta.hcsn.native-event-collection-verification.v1",
            "passed": False,
            "checks": [],
        }
        module.verify(verification)
    return {
        "schema": "hepta.hcsn.evidence-path-replay.v1",
        "scope": scope,
        "relocation": {
            "historical_path": OLD_STATUS,
            "current_path": NEW_STATUS,
            "bytes": STATUS_BYTES,
            "sha256": STATUS_SHA256,
        },
        "frozen_verifier_sha256": expected,
        "adapter_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "verification": verification,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", choices=tuple(VERIFIERS), required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = verify(args.scope)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"scope": args.scope, "passed": result["verification"]["passed"]}))


if __name__ == "__main__":
    main()

"""One-shot restore after success and failure, with zero numerical steps."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capsule_backend import CapsuleBackend
from capsule_types import CapsuleIdentity, canonical, digest


def run(args):
    anchor_path = args.capsule.parent / "ANCHOR.json"
    anchor = json.loads(anchor_path.read_text())
    expected = CapsuleIdentity.from_verified(args.capsule, anchor_path, anchor).record()
    restored = CapsuleBackend()
    restored.restore(args.source_root, args.capsule, anchor_path, expected)
    before = digest([{n: restored.codec.array_record(a) for n, a in e.a.items()} for e in restored.engines])
    failed = CapsuleBackend()
    try:
        failed.restore(args.source_root, args.capsule / "absent", anchor_path, expected)
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("initial missing capsule was not rejected")
    rows = []
    for name, backend in (("successful_first_restore", restored), ("failed_first_restore", failed)):
        try:
            backend.restore(args.source_root, args.capsule, anchor_path, expected)
        except ValueError as error:
            assert str(error) == "restore_already_attempted"
        else:
            raise AssertionError("second restore was accepted")
        assert backend.cost()["state_steps"] == backend.cost()["kernel_attempts"] == 0
        rows.append(dict(case=name, engines=len(backend.engines), cost=backend.cost(), rejected=True))
    assert len(restored.engines) == len(expected["model_ids"]) and not failed.engines
    after = digest([{n: restored.codec.array_record(a) for n, a in e.a.items()} for e in restored.engines])
    assert before == after
    print(canonical(dict(schema="hepta.capsule-lifecycle-check.v1", cases=rows,
                         state_bytes_unchanged=True, state_steps=0, kernel_attempts=0,
                         anchor_posture="UNANCHORED", authority="DENY_ALL")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("source-root", "capsule"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())

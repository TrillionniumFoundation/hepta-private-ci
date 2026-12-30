#!/usr/bin/env python3
"""One fixed additive v1.1 algebra/controlled-law step qualification."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import traceback

sys.dont_write_bytecode = True
MENU_SHA = "dc4f4bb931732101075b2a3e7d28f6b87a1a9ce5efe3dd28d9fa3f06a9dea6dd"
V1_PINS_SHA = "8b8dc6d080f2c05df34beed71c60bdfe056097fd5a1b5ca18341fdf35ca24fff"
EXPECTED_CHECKS = 419


def identity(root, pins):
    rows = []
    for item in pins["files"]:
        path = Path(item["path"])
        if path.is_absolute() or len(path.parts) != 1:
            raise ValueError("flat pinned source path required")
        raw = (root / path).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        rows.append({"path": str(path), "bytes": len(raw), "sha256": digest,
                     "match": len(raw) == item["bytes"] and digest == item["sha256"]})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--v1-source", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    own = Path(__file__).resolve().parent
    base = Path(args.v1_source).resolve()
    output = Path(args.output).resolve()
    if any(output == root or root in output.parents for root in (own, base)):
        raise ValueError("output must be outside both source directories")
    raw_menu = (own / "MENU_V11.json").read_bytes()
    if hashlib.sha256(raw_menu).hexdigest() != MENU_SHA:
        raise ValueError("v1.1 pre-frozen menu mismatch")
    menu = json.loads(raw_menu)
    base_pins_raw = (base / "SOURCE_PINS.json").read_bytes()
    if hashlib.sha256(base_pins_raw).hexdigest() != V1_PINS_SHA:
        raise ValueError("immutable v1 source pins mismatch")
    own_pins_raw = (own / "V11_SOURCE_PINS.json").read_bytes()
    base_pins, own_pins = json.loads(base_pins_raw), json.loads(own_pins_raw)
    before = {"v1": identity(base, base_pins), "v11": identity(own, own_pins)}
    if not all(row["match"] for side in before.values() for row in side):
        raise ValueError("source mismatch before candidate imports")
    for root, pins in ((base, base_pins), (own, own_pins)):
        expected_modules = {r["path"] for r in pins["files"] if r["path"].endswith(".py")}
        if {f.name for f in root.glob("*.py")} != expected_modules:
            raise ValueError("unexpected Python module could shadow a pinned import")
    output.mkdir(parents=False, exist_ok=False)
    sys.path.insert(0, str(base))
    sys.path.insert(0, str(own))
    from support import Budget, Jsonl, Checks, write_json
    from qualify_v11 import qualify
    budget = Budget(menu["max_file_bytes"], menu["max_total_bytes"])
    pair_sink = Jsonl(output / "PAIRS.jsonl", budget)
    check_sink = Jsonl(output / "CHECKS.jsonl", budget)
    checks = Checks(check_sink)
    failure, counts = None, {}
    try:
        result, counts = qualify(menu, checks, pair_sink)
        write_json(output / "C04_STEP.json", result, budget)
    except Exception as error:
        failure = {"type": type(error).__name__, "message": str(error),
                   "traceback": traceback.format_exc()}
    finally:
        pair_sink.close()
        check_sink.close()
    after = {"v1": identity(base, base_pins), "v11": identity(own, own_pins)}
    unchanged = (before == after and (base / "SOURCE_PINS.json").read_bytes() == base_pins_raw
                 and (own / "V11_SOURCE_PINS.json").read_bytes() == own_pins_raw)
    write_json(output / "SOURCE_IDENTITY.json",
               {"before": before, "after": after, "unchanged": unchanged,
                "v1_pins_sha256": V1_PINS_SHA,
                "v11_pins_sha256": hashlib.sha256(own_pins_raw).hexdigest(),
                "menu_sha256": MENU_SHA,
                "external_bundle_and_normal_execution_join_required": True}, budget)
    passed = failure is None and checks.failed == 0 and checks.total == EXPECTED_CHECKS and unchanged
    summary = {"schema": "hepta.shared_latent_joint.link_v11.actual.v1",
               "status": "PASS_FIXED_LINK_AND_C04" if passed else "FAILED",
               "checks": checks.total, "expected_checks": EXPECTED_CHECKS,
               "failed_checks": checks.failed, "failure": failure, "counts": counts,
               "source_unchanged": unchanged, "original_v1_unchanged": before["v1"] == after["v1"],
               "native_model_calls": 0, "provider_calls_inside_candidate": 0,
               "training_steps": 0, "optimizer_steps": 0, "numerical_roots": 0,
               "prescribed_controlled_law_parameter_updates": 1 if failure is None else None,
               "native_full_head_operator_theorem_numerically_qualified": False,
               "scope": "exact bound algebra and one authored C04 law step; no native/body/recursive STOP qualification"}
    write_json(output / "SUMMARY.json", summary, budget)
    print(json.dumps(summary, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Read native decisions and physical ledgers without loading the gate or model."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import traceback

import audit as legacy_audit


def read(path):
    return json.loads(Path(path).read_text())


def main(args):
    legacy_code = legacy_audit.main(args)
    p = read(args.protocol)
    out = {"schema": "hia-real-owner-independent-audit-v1", "complete": False,
           "legacy_groups": 12, "checks": [], "fatal": None, "native_gate_calls": 0, "model_calls": 0}
    def check(name, passed, evidence):
        out["checks"].append({"name": name, "passed": bool(passed), "evidence": evidence})
    try:
        if "torch" in sys.modules or "hia_choice" in sys.modules:
            raise ValueError("The independent reader does not load the gate or model")
        report = read(args.output / "HIA_CHOICES.json")
        binding = read(args.output / "HIA_ADMISSION.json")
        raw = (args.protocol.parent / "muni_gate.so").read_bytes()
        identity = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                    "git_blob": hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()}
        check("exact_prior_native_bytes_and_abi_admission",
              identity == p["native_artifact"]["identity"] == binding["identity"]
              and report["binding"] == binding and binding["loaded"]
              and binding["machine"] == "x86_64" and not binding["torch_imported"]
              and binding["native_calls_at_admission"] == 0
              and binding["signature"] == "u32 select_muni_action(i32,i32,u32,i32,i32,i32,i32)"
              and not binding["new_compilation"] and not binding["tensor_backend_changed"], binding)
        result = read(args.output / "RESULT.json")
        stages, records = result["stages"], report["records"]
        previous = [stages[0]["owner_before"], stages[1]["owner_before"], stages[1]["owner_after"]]
        tokens = [stages[0]["checkpoint_before"], stages[1]["checkpoint_before"], stages[2]["checkpoint"]]
        expected = ([0, 16, 3, 0, 2, 1, -1], [1, 14, 2, 0, -1, 2, -1], [7, 2, 1, 1, -1, -1, -1])
        entered = (0, 2, 14)
        ok = report["native_entered"] == report["native_completed"] == len(records) == 3
        for i, row in enumerate(records):
            required = stages[i]["allowance"] if i < 2 else stages[i]["required_new_calls"]
            meter = [entered[i], entered[i], (entered[i] // 2) * 1097859072]
            ok = ok and (row["arguments"] == expected[i] and row["action"] == (1, 2, 0)[i]
                and row["target_step"] == (1, 7, None)[i] and row["allowance"] == required == (2, 12, 2)[i]
                and row["owner_before"] == row["owner_after"] == previous[i] and row["checkpoint"] == tokens[i]
                and row["owner_before"]["remaining_unentered_calls"] == expected[i][1]
                and 3 - len(row["owner_before"]["operations"]) == expected[i][2]
                and row["meter_before"] == row["meter_after"] == meter
                and row["complete"] and math.isfinite(row["wall_seconds"]) and row["wall_seconds"] >= 0
                and stages[i]["entered"] == stages[i]["completed"] == required)
            if i < 2:
                ok = ok and stages[i]["target_step"] == row["target_step"]
        check("native_output_drives_same_owner_physical_actions", ok, records)
        rejected = report["rejections"]
        check("stale_and_closed_tokens_rejected_before_native",
              [row["case"] for row in rejected] == ["stale_before_native", "closed_before_native"]
              and all(row["native_calls"] == row["model_calls"] == 0 and row["owner_unchanged"]
                      for row in rejected), rejected)
        legacy = read(args.output / "AUDIT.json")
        out["complete"] = legacy_code == 0 and legacy["complete"] and len(legacy["checks"]) == 12 and all(
            row["passed"] for row in legacy["checks"]) and len(out["checks"]) == 3 and all(
            row["passed"] for row in out["checks"])
    except BaseException:
        out["fatal"] = traceback.format_exc()
    with (args.output / "HIA_AUDIT.json").open("x") as stream:
        json.dump(out, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"complete": out["complete"], "legacy_groups": 12,
                      "gate_groups": len(out["checks"]), "fatal": out["fatal"]}), flush=True)
    return 0 if out["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("output", "prefix-root", "protocol"):
        parser.add_argument("--" + name, type=Path, required=True)
    raise SystemExit(main(parser.parse_args()))

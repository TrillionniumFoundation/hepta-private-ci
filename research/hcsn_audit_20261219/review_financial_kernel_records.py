"""Read-only source and archived-record review; executes no financial model."""
import argparse
import hashlib
import json
import subprocess
import tarfile
from pathlib import Path

REF = "45f4d808197b04a6a68ba4b2ac3d6f0c80944573"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.repository.resolve()
    sources = [
        "tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py",
        "tools/hcsn/unified_cell_r12_20261031/contract.py",
        "tools/hcsn/unified_cell_r12_20261031/models.py",
        "tools/hcsn/unified_cell_r12_20261031/training.py",
        "tools/hcsn/unified_cell_r12_20261031/numerics/PROTOCOL.json",
        "tools/hcsn/unified_cell_r12_20261031/numerics/VERIFICATION.json",
        "tools/hcsn/unified_cell_r12_20261031/numerics/FINAL_SUMMARY.json",
        "tools/hcsn/unified_cell_r12_20261031/numerics/NUMERICS_ZH.md",
        "tools/hcsn/unified_cell_r12_20261031/evidence/OPERATOR_EVIDENCE.tar.gz",
        "tools/hcsn/native_financial_r20_20261101/financial.rs",
        "tools/hcsn/native_financial_r20_20261101/NUMERICAL_SCOPE.md",
    ]
    identities = []
    for name in sources:
        raw = (root / name).read_bytes()
        blob = subprocess.check_output(["git", "rev-parse", REF + ":" + name], cwd=root, text=True).strip()
        observed = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if observed != blob:
            raise ValueError("Source bytes differ from fixed main")
        identities.append({"path": name, "bytes": len(raw),
                           "sha256": hashlib.sha256(raw).hexdigest(), "git_blob_sha": blob})
    base = root / "tools/hcsn/unified_cell_r12_20261031"
    archive_name = "evidence/OPERATOR_EVIDENCE.tar.gz"
    declared = json.loads((base / "evidence/ARCHIVE_MANIFEST.json").read_text())["archives"][archive_name]
    archive = base / archive_name
    if hashlib.sha256(archive.read_bytes()).hexdigest() != declared["sha256"]:
        raise ValueError("Stored archive identity differs")
    member_checks = []
    with tarfile.open(archive, "r:gz") as bundle:
        for member in declared["members"]:
            raw = bundle.extractfile(member["path"]).read()
            good = len(raw) == member["bytes"] and hashlib.sha256(raw).hexdigest() == member["sha256"]
            member_checks.append({"path": member["path"], "bytes": len(raw),
                                  "sha256": hashlib.sha256(raw).hexdigest(), "identity_matches": good})
        records = json.loads(bundle.extractfile("numerics/FINAL_RESULTS.json").read())
        fits = json.loads(bundle.extractfile("numerics/FIT_TIMING.json").read())
        joins = json.loads(bundle.extractfile("numerics/JOIN_RESULTS.json").read())
    summary, failures = {}, []
    for index, row in enumerate(records["rows"]):
        value_error = max(abs(v - w) / max(1, abs(w)) for v, w in zip(row["actual"], row["reference"]))
        jac_error = max(abs(v - w) / max(1, abs(w))
                        for actual, reference in zip(row["jacobian"], row["reference_jacobian"])
                        for v, w in zip(actual, reference))
        value_gate = 2e-8 if row["mode"] == "candidate64" else 8e-7
        passed = value_error <= value_gate and jac_error <= 2e-5 and row["reference_halving_error"] <= 1e-12
        shape = len(row["actual"]) == 5 and len(row["jacobian"]) == 5 and all(len(x) == 10 for x in row["jacobian"])
        if (not shape or passed != row["passed"] or abs(value_error - row["value_error"]) > 1e-15
                or abs(jac_error - row["jacobian_error"]) > 1e-15):
            failures.append(index)
        name = row["mode"] + ("_box" if row["inside_unchanged_box"] else "_extension")
        item = summary.setdefault(name, {"rows": 0, "passed": 0, "maximum_value_error": 0.0,
                                         "maximum_jacobian_error": 0.0})
        item["rows"] += 1
        item["passed"] += passed
        item["maximum_value_error"] = max(item["maximum_value_error"], value_error)
        item["maximum_jacobian_error"] = max(item["maximum_jacobian_error"], jac_error)
    missing = ["tools/hcsn/calibrated_operator_r11_20261031/numerics/reference.py",
               "tools/hcsn/calibrated_operator_r11_20261031/numerics/EVIDENCE_ARCHIVE.json"]
    output = {
        "schema": "hcsn.financial-kernel-source-and-stored-record-review.v1", "ref": REF,
        "source_identities": identities, "archive_members_checked": member_checks,
        "all_archive_member_identities_match": all(row["identity_matches"] for row in member_checks),
        "numerical_records_checked": len(records["rows"]), "record_arithmetic_mismatches": failures,
        "recomputed_summary": summary, "stored_candidate_join_summary": joins["summary"],
        "stored_short_fit_records": [{"mode": row["mode"], "seconds": row["seconds"],
                                       "trajectory_rows": len(row["trajectory"]),
                                       "initial_loss": row["trajectory"][0]["loss"],
                                       "final_loss": row["trajectory"][-1]["loss"]}
                                      for row in fits["runs"]],
        "named_replay_inputs_absent_from_fixed_tree": [{"path": name,
            "working_file_absent": not (root / name).exists(),
            "tree_entry": subprocess.check_output(["git", "ls-tree", REF, "--", name], cwd=root, text=True).strip()}
            for name in missing],
        "new_financial_scientific_executions": 0,
        "limits": ["Checks source bytes and recomputes stored scalar errors, shapes and pass flags only.",
                   "Does not recompute the financial values, Jacobians or 80-digit reference.",
                   "Original finite development observations do not prove uniform accuracy over the entire parameter box.",
                   "Missing named replay files do not imply absence from all historical branches or external archives."],
    }
    with args.output.open("x") as stream:
        json.dump(output, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"members": len(member_checks), "identities_passed": output["all_archive_member_identities_match"],
                      "rows": len(records["rows"]), "bad": failures, "new_financial_scientific_executions": 0}))


if __name__ == "__main__":
    main()

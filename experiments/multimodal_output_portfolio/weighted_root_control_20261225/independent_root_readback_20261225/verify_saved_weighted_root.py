"""Read retained bytes and arithmetic only; never import a model or rerun a forward."""
from decimal import Decimal as D, localcontext
import hashlib
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT/"source"
RESULTS = SOURCE/"results/local_public_synthetic_v1"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def original(path, expected):
    raw = path.read_bytes()
    assert len(raw) == expected["bytes"]
    assert hashlib.sha256(raw).hexdigest() == expected["sha256"]


def main():
    manifest = json.loads((SOURCE/"SOURCE_MANIFEST.json").read_bytes())
    for name, expected in manifest["execution_files"].items():
        original(SOURCE/name, expected)
    result_manifest = json.loads((RESULTS/"RESULT_MANIFEST.json").read_bytes())
    for name, expected in result_manifest.items():
        original(RESULTS/name, expected)
    qualification = json.loads((RESULTS/"QUALIFICATION.json").read_bytes())
    trial = json.loads((RESULTS/"TRAINING_TRIAL.json").read_bytes())
    laws = json.loads((RESULTS/"PATH_LAWS.json").read_bytes())
    assert qualification["passed"] and trial == qualification["training_trial"]
    assert trial["steps"] == [0.001, 0.01, 0.1]
    assert trial["full_anchor_vjp_calls"] == 1 and not trial["law_parameters_optimized"]
    blocks = trial["optimized_blocks"]
    assert len(blocks) == 9
    updates = []
    with np.load(RESULTS/"RETAINED_ARRAYS.npz", allow_pickle=False) as arrays:
        assert len(arrays.files) == qualification["retained_array_count"] == 935
        finite_elements = 0
        for name in arrays.files:
            value = arrays[name]
            assert value.dtype.kind in "biuf", name
            assert np.isfinite(value).all(), name
            finite_elements += value.size
        for index, step in enumerate(trial["steps"]):
            row = {}
            for name in blocks:
                anchor = arrays["baseline_parameter_"+name]
                gradient = arrays["anchor_gradient_"+name]
                actual = arrays[f"candidate_{index}_parameter_"+name]
                expected = anchor-step*gradient
                assert actual.shape == expected.shape and actual.dtype == expected.dtype
                assert actual.tobytes() == expected.tobytes(), (index, name)
                row[name] = int(actual.size)
            updates.append({"index": index, "step": step, "exact_F64_words_by_block": row})
    fd = qualification["gradient_checks"]
    assert len(fd["records"]) == fd["count"] == 48
    maximum = 0.
    for row in fd["records"]:
        a, b = row["analytic"], row["central_difference"]
        error = abs(a-b)/max(1., abs(a), abs(b))
        assert error == row["scaled_error"] and error <= fd["tolerance"]
        maximum = max(maximum, error)
    assert maximum == fd["maximum_scaled_error"]
    assert len(fd["negative_controls"]) == 7
    for control in fd["negative_controls"]:
        for row in control["checks"]:
            assert row["complete_error"] <= fd["tolerance"]
            assert row["omitted_error"] > max(1e-10, 20*row["complete_error"])
    summaries = {}
    with localcontext() as context:
        context.prec = 90
        for name, rows in laws.items():
            assert len(rows) == 42
            terms, works, mass_errors = [], [], []
            for cohort in (0, 1):
                selected = [r for r in rows if r["context"] == cohort]
                paths = {tuple(tuple(x) for x in r["path"]) for r in selected}
                assert len(selected) == len(paths) == 21
                assert {len(path) for path in paths} == {0, 1, 2}
                for row in selected:
                    assert row["work_units"] == 4+18*len(row["path"])
                    assert row["cost"] == .0005*row["work_units"]
                    assert all(a in (1, 2) and s in (-1, 1) for a, s in row["path"])
                    terms.append((D.from_float(row["log_mass"])
                                  -4*D.from_float(row["external_net_terminal_ce"])).exp())
                    works.append(D.from_float(row["log_mass"]).exp()*row["work_units"])
                mass_errors.append(abs(sum(D.from_float(r["log_mass"]).exp()
                                           for r in selected)-1))
            assert max(mass_errors) < D("2e-13")
            ce = -(sum(terms)/2).ln()/4
            summaries[name] = {"external_net_ce_decimal90": str(ce),
                "mean_work_decimal90": str(sum(works)/2),
                "maximum_path_mass_error_decimal90": str(max(mass_errors)),
                "complete_paths": len(rows)}
        baseline = D(summaries["baseline"]["external_net_ce_decimal90"])
        for name, summary in summaries.items():
            summary["external_ce_gain_decimal90"] = str(D(summary["external_net_ce_decimal90"])-baseline)
    eligible = [r for r in trial["candidate_records"] if
                r["recursive_ndu"] > trial["baseline"]["recursive_ndu"]+1e-10
                and r["external_net_ce"] >= trial["baseline"]["external_net_ce"]+1e-10]
    expected = min(eligible, key=lambda r: (-r["recursive_ndu"], r["index"])) if eligible else None
    selected = "baseline" if expected is None else "candidate_"+str(expected["index"])
    assert selected == trial["selected"] == "candidate_2"
    for row in qualification["runtime_routes"]["records"]:
        assert row["work_units"] == 4+18*len(row["path"])
        assert sum(e["units"] for e in row["ledger"]) == row["work_units"]
        assert row["work_units"]+row["remaining_units"] == 40
        assert all(e["status"] == "completed" for e in row["ledger"])
    for row in qualification["billed_failed_attempts"]:
        assert sum(e["units"] for e in row["ledger"]) == row["charged_units"]
        assert row["charged_units"]+row["remaining_units"] == 40
        assert row["ledger"][-1]["status"] == "failed_attempt"
    output = {"schema": "hepta.root.independent-weighted-root-readback.v1",
        "source_commit": "c857bd006a0382c6ea1e16f495ad7d8a2733c91a",
        "source_manifest_sha256": digest(SOURCE/"SOURCE_MANIFEST.json"),
        "qualification_sha256": digest(RESULTS/"QUALIFICATION.json"),
        "retained_arrays_sha256": digest(RESULTS/"RETAINED_ARRAYS.npz"),
        "new_source_members_rehashed": len(manifest["execution_files"]),
        "shared_upstream_members_not_rehashed_in_this_review": len(manifest["reference_files"]),
        "original_result_files_rehashed": len(result_manifest),
        "retained_array_count": 935, "finite_retained_elements": finite_elements,
        "same_anchor_updates": updates, "saved_FD_maximum_recomputed": maximum,
        "saved_paths_independent_decimal90": summaries, "selected_recomputed": selected,
        "runtime_path_ledgers_checked": len(qualification["runtime_routes"]["records"]),
        "billed_failure_ledgers_checked": len(qualification["billed_failed_attempts"]),
        "model_imports": 0, "new_forwards": 0, "new_gradients": 0, "new_training": 0,
        "qualification_rerun": False,
        "scope": "Retained original-byte identity, F64 SGD word reconstruction and Decimal path integration. No recomputation of physical dynamics, new data, new statistical test or global optimum."}
    destination = ROOT/"ROOT_INDEPENDENT_READBACK.json"
    with destination.open("x") as stream:
        json.dump(output, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({k: output[k] for k in ("new_source_members_rehashed",
        "original_result_files_rehashed", "retained_array_count", "saved_FD_maximum_recomputed",
        "selected_recomputed", "new_forwards")}))


if __name__ == "__main__":
    main()

"""Independently check all retained Direct arrays and recompute every ratio."""
import argparse
import hashlib
import json
from pathlib import Path
import random


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def main(args):
    import numpy as np
    require(not args.output.exists(), "create-only analysis output")
    source = args.results / "results.json"
    results = json.loads(source.read_text())
    require(results["complete"] and len(results["runs"]) == 12, "complete twelve-run result")
    require(results["direct_comparison_manifest_sha256"] == "2d864652a59d00d799e8cce05cc4bbd3b513c86a8a94addd2a79fba32bc2b9a0", "comparison identity")
    require(results["implementation_manifest_sha256"] == "15522cad8edb70c3029b3c99a782c1a1d3d81aed125f2dd944cda8aec6bc2aaf", "state identity")
    manifest = args.inputs / "direct/FROZEN_DIRECT.json"
    require(sha(manifest) == "ed73d142b31cbc882d639dbeabc4e4ebe7a0f18e3b6f054df92e777386298cd4", "input manifest identity")
    files = json.loads(manifest.read_text())["files"]
    require(results["metadata"]["dataset_sha256"] == files["fast/inputs/cases.npz"], "data identity")
    require(results["metadata"]["direct_source_sha256"] == files["direct/direct_guard.py"], "unchanged Direct source identity")
    require(results["order_seed"] == 18022 and results["repeats"] == 3, "declared order")
    require(all(v == "1" for v in results["metadata"]["thread_limits"].values())
            and len(results["metadata"]["thread_limits"]) == 4, "recorded thread limits")
    rng = random.Random(18022)
    order = []
    for width in (8, 256):
        for repeat in range(3):
            arms = ["DENSE", "VECTOR"]
            rng.shuffle(arms)
            order.extend((width, repeat, arm) for arm in arms)
    require([(r["width"], r["repeat"], r["arm"]) for r in results["runs"]] == order, "complete fixed run order")
    references, checked, elements = {}, [], 0
    for width in (8, 256):
        name = f"fast/expected/predictions-{width}-q24_exact.npz"
        path = args.inputs / name
        require(sha(path) == files[name], "frozen reference arrays")
        with np.load(path, allow_pickle=False) as data:
            references[width] = {key: data[key].copy() for key in ("predictions", "proposals", "statuses")}
    for row in results["runs"]:
        identity = f"w{row['width']}-{row['arm']}-r{row['repeat']}"
        require(row["identity"] == identity, "run identity")
        path = args.results / (identity + ".npz")
        require(sha(path) == row["archive_sha256"], "archive identity")
        with np.load(path, allow_pickle=False) as archive:
            require(set(archive.files) == {"predictions", "proposals", "statuses"}, "array member set")
            arrays = {name: archive[name].copy() for name in archive.files}
        for name, array in arrays.items():
            expected = references[row["width"]][name]
            require(array.dtype == expected.dtype and array.shape == (2, 15607)
                    and np.array_equal(array, expected), "full frozen array equality")
            key = {"predictions": "prediction_sha256", "proposals": "proposal_sha256", "statuses": "status_sha256"}[name]
            require(hashlib.sha256(array.tobytes()).hexdigest() == row[key], "recorded array hash")
            elements += array.size
        rejected = [np.flatnonzero(arrays["predictions"][phase] < 0).tolist() for phase in (0, 1)]
        require(rejected == row["abstention_ids"], "full refusal identities")
        for phase in (0, 1):
            require(row["counts"][phase].get("unresolved", 0) == len(rejected[phase]), "refusal counts")
            require(all(row["counts"][phase][key] == 0 for key in ("fallback_calls", "fallback_rows", "fallback_certified")), "unchanged no-repeat-fallback path")
        require(row["rebuild_checks"] == 88 and row["candidate_solve_calls"] == {8: 3943, 256: 169}[row["width"]], "complete event and boundary counts")
        require(row["cpu_ns"] == sum(row["phase_cpu_ns"])
                and row["cpu_ns"] == sum(row["cost_ns"].values()) + row["measured_other_cpu_ns"], "timing partition")
        require(row["outer_run_and_diagnostic_cpu_ns"] >= row["cpu_ns"], "enclosing CPU boundary")
        checked.append(dict(identity=identity, archive_sha256=sha(path), refusal_counts=list(map(len, rejected))))
    summaries = {}
    for width in (8, 256):
        selected = [r for r in results["runs"] if r["width"] == width]
        summaries[str(width)] = {}
        for field in ("cpu_ns", "wall_ns", "integer_state_update_ns", "outer_run_and_diagnostic_cpu_ns", "outer_run_and_diagnostic_wall_ns"):
            value = lambda row: row["cost_ns"][field] if field == "integer_state_update_ns" else row[field]
            by_arm = {arm: [value(r) for r in selected if r["arm"] == arm] for arm in ("DENSE", "VECTOR")}
            medians = {arm: sorted(values)[1] for arm, values in by_arm.items()}
            pairs = [by_arm["DENSE"][i] / by_arm["VECTOR"][i] for i in range(3)]
            summary = dict(median_ns=medians, ratio_of_medians_dense_over_vector=medians["DENSE"] / medians["VECTOR"], paired_dense_over_vector=pairs)
            require(summary == results["summary"][str(width)][field], "independent timing summary")
            summaries[str(width)][field] = summary
    report = dict(schema="hepta-r18-sparse-direct-independent-analysis-v1", passed=True,
        result_sha256=sha(source), checker_sha256=sha(Path(__file__)), runs=len(checked), arrays=len(checked) * 3,
        checked_array_elements=elements, direct_boundary_rebuilds=12 * 88, checked=checked, summary=summaries,
        shared_source_and_load_cpu_ns=results["source_verification_and_load_cpu_ns"],
        shared_event_preparation_cpu_ns=results["event_preparation_cpu_ns"],
        complete_entrypoint_cpu_ns=results["entrypoint_cpu_ns"], complete_entrypoint_wall_ns=results["entrypoint_wall_ns"],
        scope="same exposed data, one environment, all runs retained; no BP or user-utility evidence")
    with args.output.open("x") as out:
        json.dump(report, out, indent=2, sort_keys=True)
        out.write("\n")
    print(json.dumps({key: report[key] for key in ("passed", "runs", "arrays", "checked_array_elements", "result_sha256")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())

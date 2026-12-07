"""Post hoc descriptive error identity; no fitting or prediction modification."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fresh", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    evaluation = json.loads((args.fresh/"EVALUATION.json").read_text())
    assert evaluation["complete"] and len(evaluation["rows"]) == 240
    rows = {(r["seed"], r["distribution"], r["method"], r["stride"]): r for r in evaluation["rows"]}
    observations, data_hashes, failures = [], {}, []
    for (seed, distribution, method, stride), row in rows.items():
        if stride == 1:
            continue
        baseline = rows[(seed, distribution, method, 1)]
        paths = [args.fresh/r["artifact"] for r in (baseline, row)]
        values = []
        for path, expected in zip(paths, (baseline, row)):
            data_hashes[path.name] = sha(path)
            assert data_hashes[path.name] == expected["sha256"]
            with np.load(path, allow_pickle=False) as z:
                values.append({k: z[k] for k in z.files})
        first, stale = values
        assert np.array_equal(first["target64"], stale["target64"])
        assert np.array_equal(first["query32"], stale["query32"])
        q, y = first["query32"], first["target64"]
        e1 = first["prediction32"].astype(np.float64)-y
        delta = stale["prediction32"].astype(np.float64)-first["prediction32"].astype(np.float64)
        for branch, take in (("all", np.ones(len(q), bool)), ("A", q < 0), ("B", q > 0)):
            e, dp = e1[take], delta[take]
            first_mse = float(np.mean(e*e))
            stale_mse = float(np.mean((e+dp)**2))
            cross = float(2*np.mean(e*dp))
            shift = float(np.mean(dp))
            second = float(np.mean(dp*dp))
            variance = float(np.mean((dp-shift)**2))
            residual = stale_mse-first_mse-cross-second
            if abs(residual) > 1e-10*(1+abs(stale_mse)):
                failures.append({"key": [seed, distribution, method, stride, branch], "residual": residual})
            observations.append({"seed": seed, "distribution": distribution, "method": method,
                "stride": stride, "branch": branch, "count": int(take.sum()),
                "stride1_mse": first_mse, "stale_mse": stale_mse, "mse_increase": stale_mse-first_mse,
                "twice_baseline_error_cross_delta": cross, "delta_second_moment": second,
                "delta_mean": shift, "squared_delta_mean": shift*shift, "delta_variance": variance,
                "mean_shift_fraction_of_delta_second_moment": shift*shift/second if second else 0.,
                "identity_residual": residual})
    branch_rows = [r for r in observations if r["branch"] != "all"]
    summaries = []
    for method in sorted({r["method"] for r in branch_rows}):
        for stride in (2, 4, 8):
            subset = [r for r in branch_rows if r["method"] == method and r["stride"] == stride]
            summaries.append({"method": method, "stride": stride, "branch_comparisons": len(subset),
                "median_mean_shift_fraction": float(np.median([r["mean_shift_fraction_of_delta_second_moment"] for r in subset])),
                "weighted_mean_shift_fraction": sum(r["count"]*r["squared_delta_mean"] for r in subset)/sum(r["count"]*r["delta_second_moment"] for r in subset)})
    report = {"status": "pass" if not failures else "mismatch", "scope": "Post hoc descriptive decomposition on stored unchanged predictions; zero fits, no model forwards, no applied fresh mean correction.",
        "warning": "A large mean-shift share motivates an explanatory hypothesis; no fresh-derived intercept or selector is created or evaluated.",
        "fit_commit": evaluation["fit_commit"], "source_sha256": sha(Path(__file__)),
        "evaluation_sha256": sha(args.fresh/"EVALUATION.json"), "artifact_sha256": data_hashes,
        "identity_count": len(observations), "failures": failures, "summaries": summaries,
        "observations": observations}
    (args.output/"DECOMPOSITION.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    for filename, values in (("decomposition.csv", observations), ("summaries.csv", summaries)):
        with (args.output/filename).open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(values[0]))
            writer.writeheader()
            writer.writerows(values)
    print(json.dumps({k: report[k] for k in ("status", "identity_count", "failures", "summaries")}))


if __name__ == "__main__":
    main()

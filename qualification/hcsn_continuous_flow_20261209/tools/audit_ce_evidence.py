"""Read-only independent audit of sealed CE fit and frozen native evidence.

This never fits a model, calls the native evaluator, selects a new head, or writes
to a supplied evidence directory. It recomputes terminal diagnostics from the
saved F64 coefficients and metrics from already executed frozen-panel logits.
"""
import os
for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_var] = "1"
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct
import numpy as np

FAMILIES = ("h48", "h48_q48")
METHODS = ("analytic", "autograd_newton", "lbfgs")
FEATURE_SHA = "3b2432137f32100754a317027fed05c3ff2f839f3930dace448ec5277034d0e9"
LABEL_SHA = "05ba508605b9900deff899fc2589107537449f7f4c091cbdf868cf77725603b7"
TEST_LABEL_SHA = "d7e93d40cd885e86e38e52c18499fb2395f5eb870f49e91b56ab48a0e73c6bb1"
COORDINATE_SHA = {
    "h48": "fec7997d48a52239bd22c4e0471e96e815c2fcbf68e88d1a746340aa01ff8c48",
    "h48_q48": "3c1e8071b6b4a35d875e59e23e7f2015b37b9322699a6663f02706ead094bbca",
}
SOURCE_PINS = {
    "ce_newton.py": "cc870093ee6b015be4ec1f588de06f3897aad56e64638781d5972181efb71aa3",
    "run_ce_study.py": "35610fc2cacc281239abe05164021367ddd62e541b5e95447eff7749fdc73441",
    "qualify_ce_newton.py": "b92a25e0a518b40d4e3fefe6e6dd99dedff9c4499bc2aec8ab1ad78a73d477ae",
    "PROTOCOL.md": "a83ecedc2f82f0b3ee3d6ec23f13cb168e9a9f49bd68507807f27975a4b84b9a",
}
METHOD_LABELS = {"analytic": "analytic_ce_newton_cg", "autograd_newton": "autograd_ce_newton_cg",
                 "lbfgs": "autograd_ce_lbfgs"}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, expected):
    raw = path.read_bytes()
    assert digest(raw) == expected, str(path)
    return raw


def verify(directory, filename="SEALED.json", expected=None):
    raw = (directory / filename).read_bytes()
    if expected is not None:
        assert digest(raw) == expected
    seal = json.loads(raw)
    seen = set()
    for e in seal["files"]:
        name = e["path"]
        assert Path(name).name == name and name not in seen
        seen.add(name)
        b = pinned(directory / name, e["sha256"])
        assert len(b) == e["bytes"]
    return digest(raw)


def logits(path, count):
    raw = path.read_bytes()
    assert raw[:8] == b"HCPLOG01"
    assert struct.unpack_from("<I", raw, 8)[0] == count
    assert len(raw) == 12 + 40 * count
    z = np.frombuffer(raw, dtype="<f4", offset=12).reshape(count, 10)
    assert np.isfinite(z).all()
    return z


def metrics(z, y):
    z = z.astype(np.float64)
    z -= np.max(z, axis=1, keepdims=True)
    exp = np.exp(z)
    sums = np.sum(exp, axis=1)
    p = exp / sums[:, None]
    n = len(y)
    correct = int(np.sum(np.argmax(z, axis=1) == y))
    return {"correct": correct, "nll": float(np.mean(np.log(sums) - z[np.arange(n), y])),
            "brier": float(np.mean(np.sum(p * p, axis=1) - 2*p[np.arange(n), y] + 1))}


def audit(args):
    data, fits = args.data_dir, args.fits_dir
    feature_raw = pinned(data / "training/features.bin", FEATURE_SHA)
    label_raw = pinned(data / "training/labels.u8", LABEL_SHA)
    dtype = np.dtype([("raw", "u1", (16,)), ("spike", "<u2"), ("h", "<f4", (48,)),
                      ("q", "<f4", (48,)), ("parent", "<f4", (10,))])
    fit_indices = np.flatnonzero(np.arange(7494) % 5 != 0)
    f = np.frombuffer(feature_raw, dtype=dtype, offset=12)[fit_indices]
    y = np.frombuffer(label_raw, dtype="u1")[fit_indices].astype(np.int64)
    one_hot = np.eye(10)[y]
    designs = {}
    for family in FAMILIES:
        coord = json.loads(pinned(data / "fit_001" / (family + ".coordinates.json"), COORDINATE_SHA[family]))
        mu, sd = np.array(coord["mean"]), np.array(coord["sd"])
        features = f["h"].astype(np.float64)
        if family == "h48_q48":
            features = np.concatenate((features, f["q"].astype(np.float64)), axis=1)
        design = np.column_stack(((features - mu) / sd, np.ones(len(y))))
        designs[family] = (design, mu, sd)
    rows = []
    for family, li, method in itertools.product(FAMILIES, range(3), METHODS):
        name = f"{family}_{method}_l{li}"
        directory = fits / name
        fit_seal = verify(directory)
        all_result = json.loads((directory / "RESULT.json").read_bytes())
        record = json.loads((directory / (name + ".result.json")).read_bytes())
        assert all_result["fits"] == [record]
        start_raw = pinned(directory / "START.json", all_result["manifest_sha256"])
        start = json.loads(start_raw)
        assert {entry["path"]: entry["sha256"] for entry in start["source_pins"]} == SOURCE_PINS
        assert start["schedule"] == {"families": [family], "lambda_indices": [li], "methods": [method]}
        assert record["identifier"] == name and record["family"] == family
        assert record["method"] == METHOD_LABELS[method] and record["lambda_index"] == li
        assert record["lambda"] == (1e-6, 1e-4, 1e-2)[li]
        assert start["input_pins"]["training/features.bin"]["sha256"] == FEATURE_SHA
        assert start["input_pins"]["training/labels.u8"]["sha256"] == LABEL_SHA
        for coordinate_family, expected in COORDINATE_SHA.items():
            assert start["input_pins"]["fit_001/" + coordinate_family + ".coordinates.json"]["sha256"] == expected
        x, mu, sd = designs[family]
        row = {k: record.get(k) for k in ("identifier", "family", "method", "lambda", "status",
             "objective", "gradient_max", "wall_seconds", "optimization_wall_seconds",
             "final_diagnostic_seconds", "solver_dispatch_wall_seconds", "backward_calls",
             "hessian_vector_calls", "completed_newton_steps", "optimizer_iterations")}
        row.update(seal_sha256=fit_seal, main_wall_seconds=all_result["wall_seconds"],
                   preparation_wall_seconds=sum(p["preparation_wall_seconds"] for p in all_result["preparations"]))
        if record["actual_head"].get("materialized"):
            theta_raw = pinned(directory / (name + ".theta.f64"), record["actual_head"]["theta_sha256"])
            theta = np.frombuffer(theta_raw, dtype="<f8").reshape(x.shape[1], 10)
            z = x @ theta
            z -= z.max(axis=1, keepdims=True)
            e = np.exp(z)
            s = e.sum(axis=1, keepdims=True)
            p = e / s
            lam = record["lambda"]
            objective = np.mean(np.log(s[:, 0]) - z[np.arange(len(y)), y]) + lam * np.sum(theta[:-1]**2)/2
            # Separate design-products differ from the optimizer's residual-product expression.
            gradient = (x.T @ p - x.T @ one_hot) / len(y)
            gradient[:-1] += lam * theta[:-1]
            gmax = float(np.max(np.abs(gradient)))
            objgap = abs(float(objective) - record["objective"])
            ggap = abs(gmax - record["gradient_max"])
            assert objgap <= 1e-12 and ggap <= 1e-12, name
            if record["status"] == "converged":
                assert record["gradient_gate"] is True and gmax <= 1e-8, name
            weights = (theta[:-1]/sd[:, None]).T
            bias = theta[-1] - weights @ mu
            actual = b"HCPHEAD1" + struct.pack("<I", len(mu)) + weights.astype("<f4").tobytes() + bias.astype("<f4").tobytes()
            saved = pinned(directory / (name + ".head"), record["actual_head"]["head_sha256"])
            assert actual == saved, name
            row.update(independent_objective=float(objective), independent_gradient_max=gmax,
                       independent_objective_discrepancy=objgap, independent_gradient_discrepancy=ggap,
                       physical_f32_bytes_reproduced=True)
        rows.append(row)
    result = {"fit_rows": len(y), "fit_class_counts": np.bincount(y, minlength=10).tolist(),
              "all_18_seals_verified": True, "rows": rows,
              "sums": {k: sum(r[k] or 0 for r in rows) for k in ("wall_seconds", "optimization_wall_seconds",
                      "final_diagnostic_seconds", "solver_dispatch_wall_seconds", "main_wall_seconds",
                      "preparation_wall_seconds", "backward_calls", "hessian_vector_calls")},
              "quality_audited": False, "new_optimization_steps": 0, "new_native_forwards": 0}
    if args.selection_dir is not None:
        selection_dir, quality_dir = args.selection_dir, args.quality_dir
        assert quality_dir is not None
        quality = json.loads((quality_dir / "RESULT.json").read_bytes())
        verify(selection_dir, "FROZEN_SELECTION.json", quality["selection_freeze_sha256"])
        verify(quality_dir)
        selection = json.loads((selection_dir / "SELECTION.json").read_bytes())
        y_test = np.frombuffer(pinned(data / "public_test/labels.u8", TEST_LABEL_SHA), dtype="u1")
        audited = []
        descriptions = {r["candidate_id"]: r for r in selection["candidates"]}
        alias_metadata_differences = []
        pred = {}
        for name in selection["evaluation_ids"]:
            record = quality["results"][name]
            actual_name = record.get("identical_head_reused_from", name)
            z = logits(quality_dir / (actual_name + ".test.logits"), 3498)
            recomputed = metrics(z, y_test)
            assert recomputed["correct"] == record["public_test"]["correct"]
            for key in ("nll", "brier"):
                assert abs(recomputed[key] - record["public_test"][key]) < 1e-12
            pred[name] = np.argmax(z, axis=1)
            audited.append({"identifier": name, **recomputed})
            for field in ("solver_converged", "calibrated_flag"):
                if record[field] != descriptions[name][field]:
                    alias_metadata_differences.append({"identifier": name, "field": field,
                        "selection_value": descriptions[name][field], "result_alias_value": record[field]})
        for pair in quality["same_lambda_raw_pairs"]:
            differences = int(np.sum(pred[pair["left"]] != pred[pair["right"]]))
            assert differences == pair["prediction_changes"]
        result.update(quality_audited=True, quality_rows=audited,
                      quality_selection_seal_verified=True, quality_evaluation_seal_verified=True,
                      all_saved_public_predictions_and_metrics_reproduced=True,
                      alias_metadata_differences=alias_metadata_differences,
                      metadata_authority="SELECTION.candidates; numeric outputs may be identical-head aliases")
    with args.out.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"out": str(args.out), "fits": len(rows), "quality_audited": result["quality_audited"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--fits-dir", required=True, type=Path)
    parser.add_argument("--selection-dir", type=Path)
    parser.add_argument("--quality-dir", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    audit(parser.parse_args())

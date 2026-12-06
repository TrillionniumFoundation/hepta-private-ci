"""Independent stored-array audit.  No generator, network, solver or refit import."""

import argparse
import hashlib
import json
from pathlib import Path
import resource
import time

import numpy as np

LAMBDAS = (1e-6, .01, 1.)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {key: archive[key] for key in archive.files}


def exact(a, b):
    return a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()


def scores(prediction, target, query):
    residual = prediction.astype(np.float64) - target
    return dict(mse=float(np.mean(residual ** 2)), a_mse=float(np.mean(residual[query == -1] ** 2)),
                b_mse=float(np.mean(residual[query == 1] ** 2)))


def stored_view(folder, prefix, role, name):
    record = arrays(folder / (prefix + "_" + role + "_receiver.npz"))
    local = arrays(folder / (prefix + "_" + role + "_local.npz"))
    if set(record) != {"payload32", "received", "local_query32"}:
        raise AssertionError("unexpected receiver field")
    if not exact(record["payload32"][~record["received"]], np.zeros_like(record["payload32"][~record["received"]])):
        raise AssertionError("nonzero unreceived payload")
    guard = json.loads((folder / (prefix + "_" + role + "_guard.json")).read_text())
    if not guard["all_bitwise"] or not all(guard["checks"].values()) or len(guard["checks"]) != 7:
        raise AssertionError("recorded replay guard incomplete")
    for item in (guard["receiver"], guard["local"]):
        if sha(folder / item["artifact"]) != item["sha256"]:
            raise AssertionError("guard artifact link differs")
    if name == "T":
        n = len(record["payload32"])
        value = np.concatenate([record["payload32"].reshape(n, 240), record["received"].reshape(n, 80).astype(np.float32)], axis=1)
    else:
        value = local[{"Z": "features32", "H": "state32", "U": "drive32"}[name]]
    return value, record["local_query32"], guard


def make_design(value, query, center, scale, projection, phase):
    result = np.ones((len(value), value.shape[1] + len(phase) + 1), dtype=np.float32)
    for group, sign in enumerate((-1, 1)):
        take = query == sign
        normalized = (value[take] - center[group]) / scale[group]
        result[take, :value.shape[1]] = normalized
        if len(phase):
            result[take, value.shape[1]:-1] = (
                np.sqrt(2. / 64) * np.cos(normalized.astype(np.float64) @ projection + phase)).astype(np.float32)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fit", type=Path, required=True)
    parser.add_argument("--expected-seal", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.perf_counter(), time.process_time()
    if sha(args.fit / "CANDIDATES.json") != args.expected_seal:
        raise AssertionError("unsealed fit")
    closure = json.loads((args.fit / "CANDIDATES.json").read_text())
    if set(closure) != {p.name for p in args.fit.iterdir() if p.is_file() and p.name != "CANDIDATES.json"}:
        raise AssertionError("fit member set differs")
    for name, digest in closure.items():
        if Path(name).name != name or sha(args.fit / name) != digest:
            raise AssertionError("fit member differs: " + name)
    fit = json.loads((args.fit / "FIT.json").read_text())
    if not fit["complete"] or fit["fresh_access"] or len(fit["rows"]) != 576 or len(fit["selected"]) != 576:
        raise AssertionError("fit not complete or cardinality differs")
    selected = {(r["seed"], r["family"], r["law"], r["policy"], r["view"], r["basis"]): r for r in fit["selected"]}
    if len(selected) != 576:
        raise AssertionError("duplicate selection")
    checked, maximum_normal, maximum_intercept = [], 0., 0.
    prediction_checks, head_checks, normalization_checks, selection_checks = 0, 0, 0, 0
    for row in fit["rows"]:
        seed, family, law, policy, view, basis = (row[key] for key in ("seed", "family", "law", "policy", "view", "basis"))
        prefix = f"{seed}_{family}_{law}_{policy}"
        tasks = [arrays(args.fit / f"{seed}_{law}_{role}_task.npz") for role in ("train", "valid")]
        raw = [stored_view(args.fit, prefix, role, view) for role in ("train", "valid")]
        for task, (value, local_query, _) in zip(tasks, raw, strict=True):
            if not exact(local_query, task["x"][:, :, 4]) or not exact(local_query[:, -1], task["query"]):
                raise AssertionError("local query differs from task")
            if not np.all(np.isfinite(value)) or value.dtype != np.float32:
                raise AssertionError("bad stored view")
        artifact = args.fit / row["artifact"]
        if sha(artifact) != row["sha256"]:
            raise AssertionError("candidate link differs")
        head = arrays(artifact)
        if not exact(head["weights32"], head["weights64"].astype(np.float32)):
            raise AssertionError("deployment coefficients differ from stored FP64 solve")
        groups = [raw[0][0][tasks[0]["query"] == sign] for sign in (-1, 1)]
        center = np.asarray([g.mean(0) for g in groups], dtype=np.float32)
        scale = np.asarray([np.maximum(g.std(0), 1e-6) for g in groups], dtype=np.float32)
        if not exact(center, head["center32"]) or not exact(scale, head["scale32"]):
            raise AssertionError("normalizer was not frozen from original training view")
        normalization_checks += 2
        features = arrays(args.fit / f"basis_{view}_{basis}.npz")
        d = raw[0][0].shape[1]
        rng = np.random.default_rng(510001 + d)
        expected_projection = rng.normal(0, 1 / np.sqrt(d), (d, 64)) if basis == "affine_rff64" else np.zeros((d, 0))
        expected_phase = rng.uniform(0, 2 * np.pi, 64) if basis == "affine_rff64" else np.zeros(0)
        if not exact(features["projection64"], expected_projection) or not exact(features["phase64"], expected_phase):
            raise AssertionError("public fixed basis differs")
        designs = [make_design(values[0], task["query"], center, scale, features["projection64"], features["phase64"])
                   for values, task in zip(raw, tasks, strict=True)]
        recomputed_valid = []
        for candidate, ridge in enumerate(LAMBDAS):
            for role_index, role in enumerate(("train", "valid")):
                design, task = designs[role_index], tasks[role_index]
                prediction = np.empty(len(task["y"]), dtype=np.float32)
                for group, sign in enumerate((-1, 1)):
                    take = task["query"] == sign
                    prediction[take] = design[take] @ head["weights32"][candidate, group]
                if not exact(prediction, head[role + "_prediction32"][candidate]):
                    raise AssertionError("stored prediction differs")
                metric = scores(prediction, task["y"], task["query"])
                reported = row["training" if role == "train" else "validation"][candidate]
                if metric != reported:
                    raise AssertionError("reported candidate metrics differ")
                if role == "valid":
                    recomputed_valid.append(metric["mse"])
                prediction_checks += 1
            for group, sign in enumerate((-1, 1)):
                take = tasks[0]["query"] == sign
                x, y = designs[0][take, :-1].astype(np.float64), tasks[0]["y"][take]
                weight = head["weights64"][candidate, group]
                residual = x @ weight[:-1] + weight[-1] - y
                normal = float(np.max(abs(x.T @ residual + len(y) * ridge * weight[:-1]), initial=0.)
                               / (1 + np.max(abs(x.T @ y), initial=0.)))
                intercept = float(abs(residual.mean()) / (1 + abs(y.mean())))
                maximum_normal, maximum_intercept = max(maximum_normal, normal), max(maximum_intercept, intercept)
                if normal > 1e-7 or intercept > 1e-9:
                    raise AssertionError("stored fixed-basis solution fails stationarity")
                head_checks += 1
        choice = min(range(3), key=lambda index: recomputed_valid[index])
        key = (seed, family, law, policy, view, basis)
        if (row["lambda_index"] != choice or selected[key]["lambda_index"] != choice
                or selected[key]["lambda"] != LAMBDAS[choice]
                or selected[key]["artifact"] != row["artifact"] or selected[key]["sha256"] != row["sha256"]):
            raise AssertionError("first-min selection differs")
        selection_checks += 1
        checked.append({"artifact": row["artifact"], "sha256": row["sha256"], "selected_index": choice,
                        "validation_mse": recomputed_valid, "reported_ranks": [q["centered_numerical_rank"] for q in row["head_solve"]["groups"]]})
    for name, digest in closure.items():
        if sha(args.fit / name) != digest:
            raise AssertionError("sealed file changed during audit")
    result = {"schema": "hepta.receiver-stored-fit-audit.v1", "status": "complete", "fit_seal": args.expected_seal,
              "candidate_grids": len(checked), "lambda_heads": 1728, "branch_stationarity_checks": head_checks,
              "bitwise_prediction_checks": prediction_checks, "bitwise_normalizer_checks": normalization_checks,
              "first_min_selection_checks": selection_checks, "maximum_relative_normal_residual": maximum_normal,
              "maximum_relative_intercept_residual": maximum_intercept,
              "network_forwards": 0, "fits": 0, "svds": 0, "fresh_access": False,
              "rank_note": "Ranks are reported by the original sealed SVD; this audit performs no new SVD or rank claim.",
              "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
              "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, "rows": checked}
    (args.output / "AUDIT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key != "rows"}, indent=2))


if __name__ == "__main__":
    main()

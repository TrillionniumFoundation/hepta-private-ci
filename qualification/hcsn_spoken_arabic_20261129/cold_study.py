"""Three alternating same-objective fresh-process solver comparisons on one hosted CPU."""
import argparse
import hashlib
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request


SEEDS = (71, 137, 263)
ARCHIVE_SHA = "3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d"
MEMBERS = {"Train_Arabic_Digit.txt": "cecd3ee9951658e5391f0342e9b6467ba7c0e7ecff5c9012b9c1ed9f81b97bc6",
           "Test_Arabic_Digit.txt": "de40eac66ce18fca8924bad592002ee7ef646fc84d48b065ce21ac9f88946922"}
URL = "https://archive.ics.uci.edu/static/public/195/spoken%2Barabic%2Bdigit.zip"
PIN = {"study.py": "e3e09d612562cabdfa08a893d34d3479b1c1e736864a9401dc139ebeb3b8519a",
       "COLD_PROTOCOL.md": "47f910780b2df4fb3e35458183b2848de6023d0bd507769325bc35d95594bff7"}
HERE = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_sources():
    for name, expected in PIN.items():
        if digest((HERE / name).read_bytes()) != expected:
            raise ValueError(f"source pin mismatch: {name}")


def save(path, values):
    path.write_text(json.dumps(values, allow_nan=False, indent=2) + "\n", encoding="utf-8")


def stage(timers, name, since):
    timers[name] = time.perf_counter() - since
    return time.perf_counter()


def child(args):
    start = time.perf_counter()
    check_sources()
    for var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[var] = "1"
    import numpy as np
    import scipy
    from scipy import linalg, optimize, special
    import torch
    import study

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    timers = {}
    tic = stage(timers, "imports_and_local_identity", start)
    expected_modules = [(study.original, "da2a5ae3e2160c901820017323c65da868b54fa5a540ae15637442a6a8099d2b"),
                        (study.pricing, "fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35")]
    for module, expected in expected_modules:
        if digest(Path(inspect.getfile(module)).read_bytes()) != expected:
            raise ValueError("pinned original physical encoder changed")
    archive = args.data_dir / "spoken_arabic_digit.zip"
    assert archive.is_file()
    train, label, held, target, data = study.read_inputs(args.data_dir)
    if data["archive_sha256"] != ARCHIVE_SHA or any(data["files"][name]["sha256"] != val for name, val in MEMBERS.items()):
        raise ValueError("official UCI input hash mismatch")
    tic = stage(timers, "corpus_full_preprocessing_and_hashes", tic)
    indices = np.random.default_rng(args.seed + 10000).integers(0, len(train), size=(48, 24), dtype=np.int64)
    rows = torch.from_numpy(indices).flatten()
    unique, inverse = torch.unique(rows, sorted=True, return_inverse=True)
    encoder = study.make_model("original", args.seed)
    encoder.head = torch.nn.Identity()
    encoder.eval().requires_grad_(False)
    raw = study.capture(encoder, train[unique])[inverse]
    norm = study.standardize(raw)
    x = study.design(raw, norm).numpy()
    y = torch.nn.functional.one_hot(label[rows], 10).double().numpy()
    tic = stage(timers, "build_encoder_and_training_features", tic)
    n, d = x.shape
    ridge = .001
    penalty = np.eye(d) * ridge
    penalty[-1, -1] = 0
    gram = x.T @ x / n + penalty
    rhs = x.T @ y / n
    constant = np.sum(y*y) / n
    tic = stage(timers, "form_common_sufficient_statistics", tic)

    if args.child == "direct":
        weights = linalg.solve(gram, rhs, assume_a="pos", check_finite=True)
        solver = {"success": True, "method": "scipy.linalg.solve assume_a=pos", "message": "successful Cholesky solve"}
    else:
        def function(vector):
            w = vector.reshape(d, 10)
            residual = gram @ w - rhs
            loss = constant + np.sum(w * (residual - rhs))
            return loss, (2 * residual).ravel()

        result = optimize.minimize(function, np.zeros(d * 10), jac=True, method="L-BFGS-B",
                                   options={"gtol": 1e-10, "ftol": 1e-15, "maxiter": 3000,
                                            "maxfun": 10000, "maxcor": 20, "maxls": 50})
        weights = result.x.reshape(d, 10)
        solver = {"success": bool(result.success), "method": "L-BFGS-B", "message": str(result.message),
                  "status": int(result.status), "iterations": int(result.nit), "function_calls": int(result.nfev)}
    tic = stage(timers, "solve", tic)
    # Evaluate stationarity from the original sample rows, independently of the Gram objective.
    residual = x @ weights - y
    objective = np.sum(residual**2) / n + ridge * np.sum(weights[:-1]**2)
    gradient = 2 * x.T @ residual / n + 2 * penalty @ weights
    model_path, head_path = args.output / "encoder.pt", args.output / "head.npz"
    torch.save(encoder.state_dict(), model_path)
    np.savez(head_path, weights=weights, norm_mean=norm[0].numpy(), norm_scale=norm[1].numpy())
    seal = {"encoder": digest(model_path.read_bytes()), "head": digest(head_path.read_bytes()),
            "indices_sha256": digest(indices.tobytes()), "training_features_sha256": digest(x.tobytes()),
            "objective": float(objective), "max_abs_full_gradient": float(np.max(np.abs(gradient))), "solver": solver}
    save(args.output / "pre_held_seal.json", seal)
    reloaded = study.make_model("original", args.seed)
    reloaded.head = torch.nn.Identity()
    reloaded.load_state_dict(torch.load(model_path, map_location="cpu", weights_only=True), strict=True)
    reloaded.eval().requires_grad_(False)
    with np.load(head_path, allow_pickle=False) as saved:
        saved_weights = saved["weights"].copy()
        saved_norm = (torch.from_numpy(saved["norm_mean"].copy()), torch.from_numpy(saved["norm_scale"].copy()))
    tic = stage(timers, "full_row_check_seal_serialize_and_reload", tic)
    z = study.design(study.capture(reloaded, held), saved_norm).numpy()
    scores = z @ saved_weights
    labels = target.numpy()
    predicted = scores.argmax(1)
    nll = float((special.logsumexp(scores, axis=1) - scores[np.arange(len(labels)), labels]).mean())
    output = args.output / "held.npz"
    np.savez_compressed(output, logits=scores, labels=labels, predicted=predicted)
    tic = stage(timers, "complete_held_features_scores_serialization", tic)
    summary = {**seal, "seed": args.seed, "arm": args.child, "correct": int(np.sum(predicted == labels)),
               "accuracy": float(np.mean(predicted == labels)), "nll": nll,
               "unique_train_utterances": len(unique), "held_features_sha256": digest(z.tobytes()),
               "predicted_labels_sha256": digest(predicted.astype("<i8").tobytes()), "held_sha256": digest(output.read_bytes()),
               "stage_seconds": timers, "environment": {"python": sys.version.split()[0], "numpy": np.__version__,
                    "torch": str(torch.__version__), "scipy": scipy.__version__, "threads": torch.get_num_threads()},
               "source": {**PIN, "cold_study.py": digest(Path(__file__).read_bytes()), "official_archive": ARCHIVE_SHA}}
    save(args.output / "child.json", summary)


def corpus(root):
    root.mkdir(parents=True, exist_ok=True)
    path = root / "spoken_arabic_digit.zip"
    if not path.exists():
        request = urllib.request.Request(URL, headers={"User-Agent": "HCSN-cold-readout-research/1"})
        with urllib.request.urlopen(request, timeout=180) as response:
            data = response.read(40_000_001)
        if digest(data) != ARCHIVE_SHA:
            raise ValueError("UCI download has unexpected bytes")
        with tempfile.NamedTemporaryFile(dir=root, delete=False) as f:
            f.write(data)
        os.replace(f.name, path)
    if digest(path.read_bytes()) != ARCHIVE_SHA:
        raise ValueError("existing corpus has unexpected bytes")


def controller(args):
    check_sources()
    args.output.mkdir(parents=True, exist_ok=False)
    tic = time.perf_counter()
    corpus(args.data_dir)
    outside = time.perf_counter() - tic
    results, pairs = [], []
    for rep in range(3):
        order = ("direct", "lbfgs") if (SEEDS.index(args.seed) + rep) % 2 == 0 else ("lbfgs", "direct")
        records = {}
        for arm in order:
            directory = args.output / f"rep-{rep+1}-{arm}"
            directory.mkdir()
            command = [sys.executable, str(Path(__file__).resolve()), "--seed", str(args.seed), "--data-dir",
                       str(args.data_dir.resolve()), "--output", str(directory.resolve()), "--child", arm]
            tic = time.perf_counter()
            proc = subprocess.run(command, capture_output=True, text=True, check=False)
            wall = time.perf_counter() - tic
            (directory / "stdout.txt").write_text(proc.stdout, encoding="utf-8")
            (directory / "stderr.txt").write_text(proc.stderr, encoding="utf-8")
            row = {"seed": args.seed, "rep": rep + 1, "order": list(order), "arm": arm, "outer_seconds": wall,
                   "exit": proc.returncode}
            if proc.returncode == 0:
                row["summary"] = json.loads((directory / "child.json").read_text())
            results.append(row)
            records[arm] = row
            save(args.output / "trials.json", results)
            print(f"seed={args.seed} rep={rep+1} arm={arm} exit={proc.returncode} wall={wall:.4f}", flush=True)
        direct, iterative = records["direct"], records["lbfgs"]
        pair = {"seed": args.seed, "rep": rep + 1, "quality_pass": False, "order": list(order),
                "lbfgs_minus_direct_seconds": iterative["outer_seconds"] - direct["outer_seconds"],
                "lbfgs_over_direct_wall": iterative["outer_seconds"] / direct["outer_seconds"]}
        if direct["exit"] == iterative["exit"] == 0:
            a, b = direct["summary"], iterative["summary"]
            same = all(a[key] == b[key] for key in ("indices_sha256", "training_features_sha256",
                        "held_features_sha256", "predicted_labels_sha256"))
            obj_gap = abs(a["objective"] - b["objective"])
            nll_gap = abs(a["nll"] - b["nll"])
            passed = same and a["solver"]["success"] and b["solver"]["success"] and obj_gap <= 1e-10 and nll_gap <= 1e-6
            passed = passed and max(a["max_abs_full_gradient"], b["max_abs_full_gradient"]) <= 1e-6
            pair.update(quality_pass=bool(passed), objective_absolute_gap=obj_gap, nll_absolute_gap=nll_gap,
                        same_prediction_and_feature_hashes=same, direct_accuracy=a["accuracy"], lbfgs_accuracy=b["accuracy"])
        pairs.append(pair)
        save(args.output / "pairs.json", pairs)
    save(args.output / "result.json", {"seed": args.seed, "controller_corpus_download_verify_seconds": outside,
                                      "cold_processes": 6, "trials": results, "pairs": pairs})
    if any(row["exit"] != 0 for row in results):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, choices=SEEDS, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", choices=("lbfgs", "direct"))
    parsed = parser.parse_args()
    if parsed.child:
        child(parsed)
    else:
        controller(parsed)

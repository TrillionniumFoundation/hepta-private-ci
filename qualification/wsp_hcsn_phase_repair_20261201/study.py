"""One frozen three-arm replay of an actual HCSN phase checkpoint."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import struct
import subprocess
import sys
import time
import traceback
import zipfile
import zlib

IMPORT_START = time.perf_counter()
IMPORT_CPU_START = time.process_time()
import numpy as np
import torch
import torch.nn.functional as F
IMPORT_WALL = time.perf_counter() - IMPORT_START
IMPORT_CPU = time.process_time() - IMPORT_CPU_START
RUN_CREATED = False

MODEL_SHA = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
DATA_SHA = "1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64"
ARCHIVE_SHA = "65466d281accfe1060a888484d5f534b63fb912f88d86723826298e2326e3c6d"
PREFIX = 8704
HEAD = 2174
ARMS = ("KEEP", "HEAD_RIDGE", "HEAD_ADAM64")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def cpu():
    a = resource.getrusage(resource.RUSAGE_SELF)
    b = resource.getrusage(resource.RUSAGE_CHILDREN)
    return a.ru_utime + a.ru_stime + b.ru_utime + b.ru_stime


def write_json(path, data):
    raw = (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    path.write_bytes(raw)
    return sha(raw)


def parse_scores(raw, n):
    dtype = np.dtype([("class", "u1"), ("events", "<u2"), ("logits", "<f4", (10,))])
    assert len(raw) == 12 + 43 * n and raw[:8] == b"PENLOG01"
    assert struct.unpack("<I", raw[8:12])[0] == n
    a = np.frombuffer(raw, dtype=dtype, offset=12).copy()
    assert np.isfinite(a["logits"]).all()
    assert np.array_equal(a["class"], a["logits"].argmax(axis=1))
    return a


def parse_features(raw, n):
    dtype = np.dtype([("events", "<u2"), ("features", "<f4", (48,))])
    assert len(raw) == 12 + 194 * n and raw[:8] == b"PENFEA01"
    assert struct.unpack("<I", raw[8:12])[0] == n
    a = np.frombuffer(raw, dtype=dtype, offset=12).copy()
    assert np.isfinite(a["features"]).all()
    return a


def main(base):
    global RUN_CREATED
    base = base.resolve()
    source = Path(__file__).resolve().parent
    out = base / "execution_v1"
    out.mkdir(exist_ok=False)
    RUN_CREATED = True
    freeze = json.loads((base / "SOURCE_FREEZE.json").read_text())
    assert len(freeze["commit"]) == 40
    for name, pin in freeze["files"].items():
        assert sha((source / name).read_bytes()) == pin, name
    build = json.loads((base / "BUILD_RECEIPT.json").read_text())
    for role in ("reference", "instrumented"):
        assert sha(Path(build[role]["binary"]).read_bytes()) == build[role]["sha256"]
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    assert np.__version__ == "2.1.3" and torch.__version__ == "2.11.0+cpu"
    thread_env = {key: os.environ.get(key) for key in
                  ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                   "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")}
    assert all(value == "1" for value in thread_env.values())
    if importlib.util.find_spec("threadpoolctl") is not None:
        from threadpoolctl import threadpool_info
        blas_runtime = threadpool_info()
        assert all(item["num_threads"] == 1 for item in blas_runtime)
    else:
        blas_runtime = {"status": "threadpoolctl unavailable; environment recorded, actual BLAS threads unverified"}
    started = time.perf_counter()
    started_cpu = cpu()
    total_rows = 0
    events = []
    costs = {}

    def record(stage, detail):
        item = dict(stage=stage, wall=time.perf_counter() - started,
                    cpu=cpu() - started_cpu, detail=detail)
        events.append(item)
        with (out / "PROGRESS.jsonl").open("a") as f:
            f.write(json.dumps(item, allow_nan=False) + "\n")
        print(json.dumps(item, allow_nan=False), flush=True)

    def budget():
        assert cpu() - started_cpu <= 120, "scientific CPU budget"
        assert time.perf_counter() - started <= 600, "scientific wall budget"
        assert shutil.disk_usage(base).free >= 1073741824, "disk reserve"

    def native(name, role, model, framed, n, mode="scores"):
        nonlocal total_rows
        budget()
        model_pin = sha(model.read_bytes())
        argv = [build[role]["binary"], str(model), model_pin]
        if mode == "features":
            argv.append("--features")
        before_cpu, before_wall = cpu(), time.perf_counter()
        p = subprocess.run(argv, input=framed, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=45, check=False)
        (out / (name + ".stdout")).write_bytes(p.stdout)
        (out / (name + ".stderr")).write_bytes(p.stderr)
        costs[name] = dict(cpu_seconds=cpu() - before_cpu,
                           wall_seconds=time.perf_counter() - before_wall,
                           requested_full_encoder_rows=n, completed_full_encoder_rows=0,
                           returncode=p.returncode)
        if p.returncode != 0:
            record(name, dict(output_sha256=sha(p.stdout), **costs[name]))
            raise RuntimeError(f"native process failed: {name}")
        try:
            if mode == "features":
                parse_features(p.stdout, n)
            else:
                parse_scores(p.stdout, n)
        except BaseException:
            record(name, dict(output_sha256=sha(p.stdout), **costs[name]))
            raise
        total_rows += n
        costs[name]["completed_full_encoder_rows"] = n
        record(name, dict(output_sha256=sha(p.stdout), **costs[name]))
        budget()
        return p.stdout

    inputs = base / "inputs"
    model_path = inputs / "phase.bin"
    original = model_path.read_bytes()
    assert len(original) == 10664 and sha(original) == MODEL_SHA
    assert original[:8] == b"HCSNPD01"
    old_words = np.frombuffer(original[8:], dtype="<f4").copy()
    assert old_words.size == 2664 and np.isfinite(old_words).all()
    data = (inputs / "pendigits.zip").read_bytes()
    assert sha(data) == DATA_SHA
    old_compressed = (inputs / "scalar_predictions.zlib").read_bytes()
    assert sha(old_compressed) == ARCHIVE_SHA
    historical = zlib.decompress(old_compressed)
    assert sha(historical) == "cd6ae86eb645f766f369b1eb0ea675a6e3c1f9cf17de91e94b55662ff7096abb"
    (out / "historical_scalar.stdout").write_bytes(historical)
    with zipfile.ZipFile(inputs / "pendigits.zip") as z:
        train_lines = z.read("pendigits.tra").decode("ascii").splitlines()
        test_lines = z.read("pendigits.tes").decode("ascii").splitlines()
    assert len(train_lines) == 7494 and len(test_lines) == 3498

    def coordinates(lines):
        rows = []
        for line in lines:
            fields = line.split(",")
            assert len(fields) == 17
            row = [int(x) for x in fields[:16]]
            assert all(0 <= x <= 100 for x in row)
            rows.append(row)
        return np.asarray(rows, dtype="u1")

    train_x = coordinates(train_lines)
    test_x = coordinates(test_lines)
    train_y = np.asarray([int(line.split(",")[16]) for line in train_lines], dtype=np.int64)
    assert np.all((0 <= train_y) & (train_y < 10))
    train_frame = b"PEN8RAW1" + struct.pack("<I", 7494) + train_x.tobytes()
    test_frame = b"PEN8RAW1" + struct.pack("<I", 3498) + test_x.tobytes()
    (out / "train_coordinates.frame").write_bytes(train_frame)
    (out / "test_coordinates.frame").write_bytes(test_frame)
    np.save(out / "train_labels.npy", train_y, allow_pickle=False)
    record("inputs_verified", dict(test_labels_parsed=False, train_rows=7494, test_rows=3498))
    reference_raw = native("reference_test", "reference", model_path, test_frame, 3498)
    keep_raw = native("KEEP_test", "instrumented", model_path, test_frame, 3498)
    assert reference_raw == keep_raw, "same-host instrumentation changed any output byte"
    keep = parse_scores(keep_raw, 3498)
    old = parse_scores(historical, 3498)
    history_diff = old["logits"].view("<u4") != keep["logits"].view("<u4")
    history_summary = dict(
        all_output_bytes_equal=historical == keep_raw,
        logit_words_different=int(history_diff.sum()),
        max_abs_logit_difference=float(np.max(np.abs(old["logits"].astype("f8") - keep["logits"]))),
        class_differences=int(np.count_nonzero(old["class"] != keep["class"])),
        event_differences=int(np.count_nonzero(old["events"] != keep["events"])),
        same_host_instrumentation_all_bytes_equal=True,
        baseline_profile="unmodified original reader on ROG with frozen Rust1.100 flags",
    )
    write_json(out / "PROFILE_PARITY.json", history_summary)
    record("profile_parity", history_summary)
    features_raw = native("train_features", "instrumented", model_path,
                          train_frame, 7494, mode="features")
    train_features = parse_features(features_raw, 7494)
    h32 = train_features["features"].copy()
    h = h32.astype("f8")
    np.savez(out / "train_features.npz", H=h32, events=train_features["events"])

    fit_cpu, fit_wall = cpu(), time.perf_counter()
    m = h.mean(axis=0, dtype=np.float64)
    sd = np.maximum(h.std(axis=0, ddof=0, dtype=np.float64), 1e-5)
    a = (h - m) / sd
    y = np.eye(10, dtype="f8")[train_y]
    prior = y.mean(axis=0, dtype=np.float64)
    target = y - prior
    gram = a.T @ a + np.eye(48, dtype="f8")
    rhs = a.T @ target
    beta = np.linalg.solve(gram, rhs)
    normal_residual = float(np.linalg.norm(gram @ beta - rhs) / max(1.0, np.linalg.norm(rhs)))
    aug = np.vstack((a, np.eye(48, dtype="f8")))
    aug_y = np.vstack((target, np.zeros((48, 10), dtype="f8")))
    q, r = np.linalg.qr(aug, mode="reduced")
    beta_qr = np.linalg.solve(r, q.T @ aug_y)
    qr_difference = float(np.linalg.norm(beta - beta_qr) / max(1.0, np.linalg.norm(beta_qr)))
    assert np.isfinite(beta).all() and normal_residual <= 1e-8 and qr_difference <= 1e-8
    unscaled = beta / sd[:, None]
    ridge_w = np.asarray(5 * unscaled.T, dtype="<f4")
    ridge_b = np.asarray(5 * (prior - m @ unscaled), dtype="<f4")
    ridge_fit = dict(cpu_seconds=cpu() - fit_cpu, wall_seconds=time.perf_counter() - fit_wall,
                     normal_residual_relative=normal_residual, qr_difference_relative=qr_difference,
                     gram_condition=float(np.linalg.cond(gram)),
                     ideal_ridge_objective=float(np.square(a @ beta - target).sum() + np.square(beta).sum()))
    np.savez(out / "ridge_calculation.npz", mean=m, sd=sd, gram=gram, rhs=rhs,
             beta=beta, beta_qr=beta_qr, prior=prior)
    record("ridge_fit", ridge_fit)
    budget()

    fit_cpu, fit_wall = cpu(), time.perf_counter()
    weight = torch.nn.Parameter(torch.from_numpy(old_words[HEAD:HEAD + 480].reshape(10, 48).copy()))
    bias = torch.nn.Parameter(torch.from_numpy(old_words[HEAD + 480:].copy()))
    ht = torch.from_numpy(h32)
    yt = torch.from_numpy(train_y)
    optimizer = torch.optim.Adam([weight, bias], lr=0.003, betas=(0.9, 0.999),
                                 eps=1e-8, weight_decay=0.0, amsgrad=False,
                                 foreach=None, maximize=False, capturable=False,
                                 differentiable=False, fused=None)
    rng = np.random.default_rng(8529)
    indices = np.empty((64, 192), dtype=np.int64)
    losses = []
    for step in range(64):
        indices[step] = rng.integers(7494, size=192)
        ix = torch.from_numpy(indices[step])
        optimizer.zero_grad(set_to_none=True)
        loss = F.cross_entropy(F.linear(ht[ix], weight, bias), yt[ix])
        assert torch.isfinite(loss).item()
        loss.backward()
        optimizer.step()
        losses.append(float(loss.detach()))
    adam_w = weight.detach().numpy().copy()
    adam_b = bias.detach().numpy().copy()
    assert np.isfinite(adam_w).all() and np.isfinite(adam_b).all()
    np.save(out / "adam_batch_indices.npy", indices, allow_pickle=False)
    adam_fit = dict(cpu_seconds=cpu() - fit_cpu, wall_seconds=time.perf_counter() - fit_wall,
                    steps=64, sampled_exposures=12288, unique_training_rows=int(np.unique(indices).size),
                    batch_indices_raw_sha256=sha(indices.astype("<i8").tobytes()),
                    resolved_defaults=optimizer.defaults, loss_trace=losses,
                    frozen_body_training_steps=0)
    record("adam_fit", adam_fit)
    budget()

    models = {}
    patch_summaries = {}
    for name, w, b in (
        ("KEEP", old_words[HEAD:HEAD + 480].reshape(10, 48), old_words[HEAD + 480:]),
        ("HEAD_RIDGE", ridge_w, ridge_b),
        ("HEAD_ADAM64", adam_w, adam_b),
    ):
        new_head = np.concatenate((w.reshape(-1), b)).astype("<f4")
        assert new_head.size == 490 and np.isfinite(new_head).all()
        candidate = original[:PREFIX] + new_head.tobytes()
        assert len(candidate) == len(original) and candidate[:PREFIX] == original[:PREFIX]
        old_bits = np.frombuffer(original[PREFIX:], dtype="<u4")
        new_bits = new_head.view("<u4")
        changes = [dict(word_index=HEAD + i, old_bits=f"{int(old_bits[i]):08x}",
                        new_bits=f"{int(new_bits[i]):08x}")
                   for i in range(490) if old_bits[i] != new_bits[i]]
        applied = bytearray(original)
        for change in changes:
            offset = 8 + 4 * change["word_index"]
            assert applied[offset:offset + 4] == struct.pack("<I", int(change["old_bits"], 16))
            applied[offset:offset + 4] = struct.pack("<I", int(change["new_bits"], 16))
        assert bytes(applied) == candidate
        inverse = bytearray(candidate)
        for change in reversed(changes):
            offset = 8 + 4 * change["word_index"]
            assert inverse[offset:offset + 4] == struct.pack("<I", int(change["new_bits"], 16))
            inverse[offset:offset + 4] = struct.pack("<I", int(change["old_bits"], 16))
        assert bytes(inverse) == original and sha(inverse) == MODEL_SHA
        path = out / (name + ".bin")
        path.write_bytes(candidate)
        (out / (name + ".inverse.bin")).write_bytes(inverse)
        patch = dict(arm=name, original_sha256=MODEL_SHA, candidate_sha256=sha(candidate),
                     protected_prefix_sha256=sha(original[:PREFIX]), changes=changes,
                     inverse_entire_source_bytes_equal=True)
        patch_hash = write_json(out / (name + ".patch.json"), patch)
        # This is only a cached F64 diagnostic, not native classification.
        scaled_w = new_head[:480].reshape(10, 48).T.astype("f8") / 5
        scaled_b = new_head[480:].astype("f8") / 5
        beta_stored = scaled_w * sd[:, None]
        centered_bias = scaled_b + m @ scaled_w - prior
        objective = float(np.square(a @ beta_stored + centered_bias - target).sum()
                          + np.square(beta_stored).sum())
        patch_summaries[name] = dict(
            candidate_sha256=sha(candidate), patch_sha256=patch_hash,
            changed_words=len(changes), protected_prefix_unchanged=True,
            inverse_entire_source_bytes_equal=True,
            cached_f64_serialized_ridge_objective=objective,
            head_l2_norm=float(np.linalg.norm(new_head.astype("f8"))),
            head_change_l2_norm=float(np.linalg.norm(new_head.astype("f8") - old_words[HEAD:].astype("f8"))),
        )
        models[name] = path
    assert model_path.read_bytes() == original
    seal = dict(schema="hepta.hcsn-phase-candidates-sealed.v1", source_commit=freeze["commit"],
                source_freeze_sha256=sha((base / "SOURCE_FREEZE.json").read_bytes()),
                arms=patch_summaries, test_labels_parsed_this_run=False,
                test_split_previously_disclosed=True, independent_blind_test_claimed=False)
    seal_hash = write_json(out / "CANDIDATES_SEALED.json", seal)
    record("candidates_sealed", dict(sha256=seal_hash, test_labels_parsed_this_run=False))

    predictions = {"KEEP": keep}
    for arm in ("HEAD_RIDGE", "HEAD_ADAM64"):
        raw = native(arm + "_test", "instrumented", models[arm], test_frame, 3498)
        predictions[arm] = parse_scores(raw, 3498)
        assert np.array_equal(predictions[arm]["events"], keep["events"]), "fixed-body event mismatch"
    # No test labels were parsed above this line.
    test_y = np.asarray([int(line.split(",")[16]) for line in test_lines], dtype=np.int64)
    assert test_y.size == 3498 and np.all((0 <= test_y) & (test_y < 10))
    np.save(out / "test_labels.npy", test_y, allow_pickle=False)
    metrics = {}
    keep_right = keep["class"] == test_y
    for arm in ARMS:
        pred = predictions[arm]
        logits = pred["logits"].astype("f8")
        peak = logits.max(axis=1)
        nll_rows = peak + np.log(np.exp(logits - peak[:, None]).sum(axis=1)) - logits[np.arange(3498), test_y]
        right = pred["class"] == test_y
        np.save(out / (arm + ".nll_rows.npy"), nll_rows, allow_pickle=False)
        metrics[arm] = dict(correct=int(right.sum()), rows=3498,
                            accuracy=float(right.mean()), mean_nll=float(nll_rows.mean()),
                            fixes_vs_keep=int(np.count_nonzero(right & ~keep_right)),
                            breaks_vs_keep=int(np.count_nonzero(~right & keep_right)),
                            class_changes_vs_keep=int(np.count_nonzero(pred["class"] != keep["class"])),
                            event_differences_vs_keep=int(np.count_nonzero(pred["events"] != keep["events"])),
                            finite_logit_words=int(np.isfinite(logits).sum()),
                            **patch_summaries[arm])
    assert total_rows == 21486
    assert model_path.read_bytes() == original
    budget()
    result = dict(
        schema="hepta.hcsn-phase-head-repair.result.v1", status="COMPLETED_ALL_FROZEN_ARMS",
        source_commit=freeze["commit"], model_sha256=MODEL_SHA, dataset_sha256=DATA_SHA,
        candidates_seal_sha256=seal_hash, profile_parity=history_summary, metrics=metrics,
        direct_fit=ridge_fit, adam_fit=adam_fit, native_costs=costs,
        cost=dict(import_wall_seconds=IMPORT_WALL, import_cpu_seconds=IMPORT_CPU, scientific_wall_seconds=time.perf_counter() - started,
                  scientific_cpu_seconds=cpu() - started_cpu, full_encoder_rows=total_rows,
                  head_optimizer_steps=64, head_batch_forward_backward_calls=64,
                  new_body_training_steps=0, new_independent_test_rows=0),
        runtime=dict(numpy=np.__version__, torch=torch.__version__, python=sys.version,
                     torch_threads=torch.get_num_threads(), torch_interop_threads=torch.get_num_interop_threads(),
                     thread_environment=thread_env, blas_runtime=blas_runtime,
                     torch_parallel_info=torch.__config__.parallel_info()),
        original_model_unchanged=True, all_inverse_bytes_equal=True, production_eligible=False,
        independent_holdout_claimed=False, automatic_winner_selection=False,
        training_objectives_equal=False,
    )
    result_sha = write_json(out / "RESULT.json", result)
    record("completed", dict(result_sha256=result_sha, metrics=metrics))
    print(json.dumps(dict(result_path=str(out / "RESULT.json"), sha256=result_sha), allow_nan=False))


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]))
    except BaseException as error:
        if RUN_CREATED:
            failure_path = Path(sys.argv[1]) / "execution_v1" / "FAILURE.json"
            with failure_path.open("x") as stream:
                json.dump(dict(status="FAILED_KEEP", error=repr(error),
                               traceback=traceback.format_exc()), stream, indent=2)
                stream.write("\n")
        raise

"""Frozen train-only power-of-two head calibration; no network training."""
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import shutil
import struct
import subprocess
import sys
import time
import traceback

IMPORT_WALL0, IMPORT_CPU0 = time.perf_counter(), time.process_time()
import numpy as np
IMPORT_WALL, IMPORT_CPU = time.perf_counter() - IMPORT_WALL0, time.process_time() - IMPORT_CPU0
CREATED = False
RUN_LEDGER = {}
ARMS = ("KEEP", "HEAD_RIDGE", "HEAD_ADAM64")
EXPONENTS = tuple(range(-4, 5))
PREFIX = 8704
HEAD = 2174
ORIGINAL_SHA = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def cpu():
    a, b = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    return a.ru_utime + a.ru_stime + b.ru_utime + b.ru_stime


def save(path, data):
    raw = (json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    return sha(raw)


def scores(raw, n):
    dt = np.dtype([("class", "u1"), ("events", "<u2"), ("logits", "<f4", (10,))])
    assert raw[:8] == b"PENLOG01" and len(raw) == 12 + 43 * n
    assert struct.unpack("<I", raw[8:12])[0] == n
    data = np.frombuffer(raw, dtype=dt, offset=12).copy()
    assert np.isfinite(data["logits"]).all()
    assert np.array_equal(data["class"], data["logits"].argmax(axis=1))
    return data


def nll(logits, labels):
    x = logits.astype("f8")
    top = x.max(axis=1)
    rows = top + np.log(np.exp(x - top[:, None]).sum(axis=1)) - x[np.arange(len(labels)), labels]
    assert np.isfinite(rows).all()
    return rows


def min_exponent(values):
    bits = np.asarray(values, dtype="<f4").reshape(-1).view("<u4")
    bits = bits[(bits & 0x7FFFFFFF) != 0]
    if not bits.size:
        return None
    exponent = ((bits >> 23) & 255).astype(np.int64)
    assert np.all(exponent != 255)
    return int(np.where(exponent == 0, -149, exponent - 150).min())


def inverse_patch(candidate, changes):
    inverse = bytearray(candidate)
    for item in reversed(changes):
        offset = 8 + 4 * item["word_index"]
        assert HEAD <= item["word_index"] < 2664
        assert inverse[offset:offset + 4] == struct.pack("<I", int(item["new_bits"], 16))
        inverse[offset:offset + 4] = struct.pack("<I", int(item["old_bits"], 16))
    return bytes(inverse)


def main(root):
    global CREATED, RUN_LEDGER
    setup_cpu0, setup_wall0 = cpu(), time.perf_counter()
    root = root.resolve()
    source = Path(__file__).resolve().parent
    out = root / "temperature_execution_v1"
    out.mkdir(exist_ok=False)
    CREATED = True
    RUN_LEDGER = dict(phase="setup", started_cpu=setup_cpu0, started_wall=setup_wall0,
                      requested_full_encoder_rows=0, completed_full_encoder_rows=0, native_costs={})
    freeze = json.loads((root / "TEMPERATURE_SOURCE_FREEZE.json").read_text())
    for name, pin in freeze["files"].items():
        assert sha((source / name).read_bytes()) == pin, name
    parent_pins = json.loads((source / "PARENT_INPUT_MANIFEST.json").read_text())
    for name, item in parent_pins["files"].items():
        raw = (root / name).read_bytes()
        assert len(raw) == item["bytes"] and sha(raw) == item["sha256"], name
    assert np.__version__ == "2.1.3"
    thread_env = {k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}
    assert all(v == "1" for v in thread_env.values())
    rounding = ctypes.CDLL(None).fegetround
    rounding.restype = ctypes.c_int
    assert rounding() == 0
    try:
        from threadpoolctl import threadpool_info
        threads = threadpool_info()
        assert all(x["num_threads"] == 1 for x in threads)
    except ImportError:
        threads = {"status": "actual BLAS threads unverified; environment recorded"}
    build = json.loads((root / "BUILD_RECEIPT.json").read_text())
    binary = Path(build["instrumented"]["binary"])
    assert sha(binary.read_bytes()) == build["instrumented"]["sha256"]
    parent = root / "execution_v1"
    seal_raw = (parent / "CANDIDATES_SEALED.json").read_bytes()
    assert sha(seal_raw) == "c4f8efcd959717db4dcb08df325cd02569c78706d0baafabcf7e07fbf819f84f"
    parent_seal = json.loads(seal_raw)
    original = (parent / "KEEP.bin").read_bytes()
    assert sha(original) == ORIGINAL_SHA
    hraw = (parent / "train_features.stdout").read_bytes()
    assert hraw[:8] == b"PENFEA01" and len(hraw) == 12 + 7494 * 194
    hdt = np.dtype([("events", "<u2"), ("h", "<f4", (48,))])
    h = np.frombuffer(hraw, dtype=hdt, offset=12)["h"].copy()
    assert np.isfinite(h).all()
    h_exp = min_exponent(h)
    assert h_exp is not None
    h_max = np.max(np.abs(h.astype("f8")), axis=0)
    train_y = np.load(parent / "train_labels.npy", allow_pickle=False)
    assert train_y.shape == (7494,) and np.all((train_y >= 0) & (train_y < 10))
    train_frame = (parent / "train_coordinates.frame").read_bytes()
    test_frame = (parent / "test_coordinates.frame").read_bytes()
    setup_cpu, setup_wall = cpu() - setup_cpu0, time.perf_counter() - setup_wall0
    RUN_LEDGER.update(setup_cpu_seconds=setup_cpu, setup_wall_seconds=setup_wall, phase="scientific")
    start_cpu, start_wall = cpu(), time.perf_counter()
    completed_rows, requested_rows = 0, 0
    costs = RUN_LEDGER["native_costs"]

    def budget():
        assert cpu() - setup_cpu0 <= 60
        assert time.perf_counter() - setup_wall0 <= 180
        assert shutil.disk_usage(root).free >= 1073741824

    def note(stage, detail):
        RUN_LEDGER["phase"] = stage
        record = dict(stage=stage, cpu=cpu() - start_cpu,
                      wall=time.perf_counter() - start_wall, detail=detail)
        with (out / "PROGRESS.jsonl").open("a") as stream:
            stream.write(json.dumps(record, allow_nan=False) + "\n")
        print(json.dumps(record, allow_nan=False), flush=True)

    def native(name, model, frame, count):
        nonlocal completed_rows, requested_rows
        budget()
        before_cpu, before_wall = cpu(), time.perf_counter()
        requested_rows += count
        RUN_LEDGER["requested_full_encoder_rows"] = requested_rows
        note(name + "_requested", dict(rows=count, model_sha256=sha(model.read_bytes())))
        process, problem = None, None
        try:
            process = subprocess.run([str(binary), str(model), sha(model.read_bytes())],
                                     input=frame, capture_output=True, timeout=30)
        except BaseException as error:
            problem = error
        finally:
            stdout = process.stdout if process is not None else (getattr(problem, "stdout", None) or b"")
            stderr = process.stderr if process is not None else (getattr(problem, "stderr", None) or b"")
            (out / (name + ".stdout")).write_bytes(stdout)
            (out / (name + ".stderr")).write_bytes(stderr)
            cost = dict(cpu_seconds=cpu() - before_cpu,
                        wall_seconds=time.perf_counter() - before_wall,
                        requested_rows=count, completed_rows=0,
                        returncode=process.returncode if process is not None else None,
                        timed_out=isinstance(problem, subprocess.TimeoutExpired),
                        process_error=repr(problem) if problem is not None else None,
                        stdout_bytes=len(stdout), stderr_bytes=len(stderr))
            costs[name] = cost
        if problem is not None:
            note(name, cost)
            raise problem
        if process.returncode:
            note(name, cost)
            raise RuntimeError(name)
        try:
            parsed = scores(stdout, count)
        except BaseException:
            cost["frame_validation"] = "FAILED"
            note(name, cost)
            raise
        completed_rows += count
        RUN_LEDGER["completed_full_encoder_rows"] = completed_rows
        cost["completed_rows"] = count
        cost["frame_validation"] = "PASSED"
        note(name, dict(output_sha256=sha(stdout), **cost))
        return parsed

    parents, train_scores, selected, candidates = {}, {}, {}, {}
    selection_cpu, selection_wall = 0.0, 0.0
    for arm in ARMS:
        raw = (parent / (arm + ".bin")).read_bytes()
        assert sha(raw) == parent_seal["arms"][arm]["candidate_sha256"]
        assert len(raw) == 10664 and raw[:PREFIX] == original[:PREFIX]
        parents[arm] = raw
        train_scores[arm] = native(arm + "_parent_train", parent / (arm + ".bin"),
                                   train_frame, 7494)
        before_cpu, before_wall = cpu(), time.perf_counter()
        grid = []
        logits = train_scores[arm]["logits"].astype("f8")
        for k in EXPONENTS:
            value = float(nll(np.ldexp(logits, k), train_y).mean())
            grid.append(dict(k=k, inverse_temperature=2.0 ** k, training_nll=value))
        chosen = min(grid, key=lambda x: (x["training_nll"], abs(x["k"]), x["k"]))
        k = chosen["k"]
        head = np.frombuffer(raw[PREFIX:], dtype="<f4").copy()
        shifted = np.ldexp(head, k).astype("<f4")
        assert np.isfinite(shifted).all()
        assert np.array_equal(np.ldexp(shifted, -k).view("<u4"), head.view("<u4"))
        w, b = head[:480].reshape(10, 48), head[480:]
        w_exp, b_exp = min_exponent(w), min_exponent(b)
        lattice = [w_exp + h_exp] if w_exp is not None else []
        if b_exp is not None:
            lattice.append(b_exp)
        if not lattice:
            emin = 0
        else:
            emin = min(lattice)
        shat = np.abs(w.astype("f8")) @ h_max + np.abs(b.astype("f8"))
        positive_upper = float(np.nextafter(shat * (1.0 + 2.0 ** -40), np.inf).max())
        assert min(emin, emin + k) >= -125, "normality lattice gate"
        scaled_upper = math.ldexp(2 * positive_upper, max(0, k))
        assert math.isfinite(scaled_upper) and scaled_upper <= 2.0 ** 126
        candidate = raw[:PREFIX] + shifted.tobytes()
        old_bits, new_bits = head.view("<u4"), shifted.view("<u4")
        changes = [dict(word_index=HEAD + j, old_bits=f"{int(old_bits[j]):08x}",
                        new_bits=f"{int(new_bits[j]):08x}")
                   for j in range(490) if old_bits[j] != new_bits[j]]
        applied = bytearray(raw)
        for item in changes:
            pos = 8 + 4 * item["word_index"]
            assert applied[pos:pos + 4] == struct.pack("<I", int(item["old_bits"], 16))
            applied[pos:pos + 4] = struct.pack("<I", int(item["new_bits"], 16))
        assert bytes(applied) == candidate
        restored_parent = inverse_patch(candidate, changes)
        assert restored_parent == raw
        prior_patch = json.loads((parent / (arm + ".patch.json")).read_text())
        restored_original = inverse_patch(restored_parent, prior_patch["changes"])
        assert restored_original == original
        path = out / (arm + "_CAL.bin")
        path.write_bytes(candidate)
        (out / (arm + "_CAL.inverse_parent.bin")).write_bytes(restored_parent)
        (out / (arm + "_CAL.inverse_original.bin")).write_bytes(restored_original)
        patch_hash = save(out / (arm + "_CAL.patch.json"),
                          dict(parent_sha256=sha(raw), candidate_sha256=sha(candidate), changes=changes))
        selected[arm] = dict(**chosen, grid=grid, parent_sha256=sha(raw),
                             candidate_sha256=sha(candidate), patch_sha256=patch_hash,
                             changed_words=len(changes), lattice_exponent=emin,
                             positive_sum_upper=positive_upper, scaled_accumulation_upper=scaled_upper,
                             parameter_ldexp_inverse_words_equal=True, prefix_unchanged=True,
                             inverse_parent_bytes_equal=True, inverse_original_chain_bytes_equal=True)
        candidates[arm] = path
        selection_cpu += cpu() - before_cpu
        selection_wall += time.perf_counter() - before_wall
    seal_hash = save(out / "CANDIDATES_SEALED.json",
                     dict(source_commit=freeze["commit"], selected=selected,
                          selection_used_only_train_labels=True,
                          parent_test_split_previously_disclosed=True))
    note("all_candidates_sealed", dict(sha256=seal_hash, selected=selected))
    measurements = {}
    test_predictions = {}
    for arm in ARMS:
        k = selected[arm]["k"]
        measured_train = native(arm + "_CAL_train", candidates[arm], train_frame, 7494)
        expected = np.ldexp(train_scores[arm]["logits"], k)
        assert np.array_equal(measured_train["logits"].view("<u4"), expected.view("<u4")), "train scaled-word gate"
        assert np.array_equal(measured_train["events"], train_scores[arm]["events"])
        assert np.array_equal(measured_train["class"], train_scores[arm]["class"])
        parent_test = scores((parent / (arm + "_test.stdout")).read_bytes(), 3498)
        measured_test = native(arm + "_CAL_test", candidates[arm], test_frame, 3498)
        expected_test = np.ldexp(parent_test["logits"], k)
        assert np.array_equal(measured_test["logits"].view("<u4"), expected_test.view("<u4")), "test scaled-word gate"
        assert np.array_equal(measured_test["events"], parent_test["events"])
        assert np.array_equal(measured_test["class"], parent_test["class"])
        test_predictions[arm] = (parent_test, measured_test)
        measurements[arm] = dict(k=k, actual_train_nll=float(nll(measured_train["logits"], train_y).mean()),
                                 parent_train_nll=float(nll(train_scores[arm]["logits"], train_y).mean()),
                                 train_scaled_logit_words_verified=74940,
                                 test_scaled_logit_words_verified=34980,
                                 class_changes_train=0, class_changes_test=0, event_changes=0)
        measurements[arm]["training_nll_recompute_delta"] = (
            measurements[arm]["actual_train_nll"] - selected[arm]["training_nll"])
        # The hard gate is complete logit-word equality; report aggregation roundoff separately.
    # Current-run test labels are read only after all candidates and all word gates.
    test_y = np.load(parent / "test_labels.npy", allow_pickle=False)
    assert test_y.shape == (3498,)
    for arm, (old, new) in test_predictions.items():
        old_nll, new_nll = nll(old["logits"], test_y), nll(new["logits"], test_y)
        np.save(out / (arm + "_CAL.test_nll_rows.npy"), new_nll, allow_pickle=False)
        measurements[arm].update(correct=int(np.count_nonzero(new["class"] == test_y)),
                                 rows=3498, parent_test_nll=float(old_nll.mean()),
                                 calibrated_test_nll=float(new_nll.mean()),
                                 test_nll_delta=float(new_nll.mean() - old_nll.mean()))
    for arm in ARMS:
        assert (parent / (arm + ".bin")).read_bytes() == parents[arm]
    assert completed_rows == requested_rows == 55458
    budget()
    result = dict(schema="hepta.hcsn-phase-pow2-temperature.result.v1",
                  status="ALL_THREE_FROZEN_PROFILES_COMPLETE",
                  source_commit=freeze["commit"], parent_source_commit="713acf34d0695c2e999cb0aed62e6c0d234783cb",
                  candidates_seal_sha256=seal_hash, selected=selected, metrics=measurements,
                  native_costs=costs, cost=dict(setup_cpu_seconds=setup_cpu, setup_wall_seconds=setup_wall,
                    scientific_cpu_seconds=cpu() - start_cpu,
                    scientific_wall_seconds=time.perf_counter() - start_wall,
                    selection_and_patch_cpu_seconds=selection_cpu,
                    selection_and_patch_wall_seconds=selection_wall,
                    import_cpu_seconds=IMPORT_CPU, import_wall_seconds=IMPORT_WALL,
                    requested_full_encoder_rows=requested_rows, completed_full_encoder_rows=completed_rows,
                    native_batch_calls=9, scalar_training_loss_evaluations=27,
                    neural_gradient_steps=0, new_body_steps=0, new_independent_test_rows=0),
                  runtime=dict(numpy=np.__version__, python=sys.version, rounding_mode=rounding(),
                               thread_environment=thread_env, blas_runtime=threads,
                               native_binary_sha256=build["instrumented"]["sha256"]),
                  parent_artifacts_unchanged=True, all_prefixes_unchanged=True,
                  independent_holdout_claimed=False, production_eligible=False)
    result_sha = save(out / "RESULT.json", result)
    note("complete", dict(result_sha256=result_sha, metrics=measurements))


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]))
    except BaseException as error:
        if CREATED:
            save(Path(sys.argv[1]) / "temperature_execution_v1" / "FAILURE.json",
                 dict(status="FAILED_KEEP", error=repr(error), traceback=traceback.format_exc(),
                      run_ledger=RUN_LEDGER,
                      elapsed_cpu_seconds=cpu() - RUN_LEDGER["started_cpu"],
                      elapsed_wall_seconds=time.perf_counter() - RUN_LEDGER["started_wall"]))
        raise

"""One frozen author example, then two declared 256-step quadratic GD controls."""
import os
import sys
import time
import signal
import resource

START = time.monotonic()
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    if os.environ.get(key) != "1":
        raise RuntimeError("SINGLE_THREAD_ENVIRONMENT_REQUIRED")
def stopped(_signum, _frame):
    os._exit(124)
signal.signal(signal.SIGALRM, stopped)
signal.signal(signal.SIGXCPU, stopped)
signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.setitimer(signal.ITIMER_REAL, 40)
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
sys.dont_write_bytecode = True

import contextlib
import hashlib
import importlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AUTHOR = ROOT / "author_original"
OUT = ROOT / "actual_once"
OWNED = False
EXECUTION_ID = "wsp-bd719729-alter-public-ridge-gd256-v1"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write(name, data):
    need(Path(name).name == name and type(data) is bytes and len(data) <= 4 << 20, "BOUNDED_FLAT_OUTPUT")
    p = OUT / name
    with p.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    return {"path": name, **digest(data)}


def original_sources():
    raw = (ROOT / "AUTHOR_SOURCE_MANIFEST.json").read_bytes()
    manifest = json.loads(raw)
    need(manifest["repository"] == "lzrbit/ALTER" and manifest["observed_tree"] ==
         "770e482888011db216801645a3971f4627831254", "FROZEN_AUTHOR_TREE")
    need(len(manifest["files"]) == 8 and len({x["path"] for x in manifest["files"]}) == 8, "EIGHT_AUTHOR_FILES")
    for item in manifest["files"]:
        path = Path(item["path"])
        need(not path.is_absolute() and ".." not in path.parts, "AUTHOR_RELATIVE_FILE")
        content = (AUTHOR / path).read_bytes()
        need(digest(content) == {k: item[k] for k in ("bytes", "sha256")}, "AUTHOR_BYTES_UNCHANGED")
    return digest(raw), manifest


def runtime_keys():
    paths = {str(Path(sys.executable).resolve())}
    for name in ("numpy", "numpy.linalg", "numpy._core._multiarray_umath", "scipy", "scipy.linalg",
                 "scipy.linalg._fblas", "scipy.linalg._flapack"):
        module = importlib.import_module(name)
        paths.add(str(Path(module.__file__).resolve()))
    rows = []
    for path in sorted(paths):
        p = Path(path)
        need(p.is_file() and p.stat().st_size <= 64 << 20, "RUNTIME_KEY_SIZE")
        rows.append({"path": path, **digest(p.read_bytes())})
    need(sum(x["bytes"] for x in rows) <= 256 << 20, "RUNTIME_TOTAL_SIZE")
    return rows


def main():
    global OWNED
    need(sys.flags.isolated == 1 and sys.flags.dont_write_bytecode == 1, "FRESH_ISOLATED_WORKER")
    source_manifest, original = original_sources()
    need(not OUT.exists(), "NEW_ONCE_NAMESPACE")
    OUT.mkdir(mode=0o700)
    OWNED = True
    write("INTENT.json", json_bytes({"execution_id": EXECUTION_ID, "author_source_manifest": source_manifest,
          "author_example_executions_planned": 1, "gradient_controls": ["fixed_B_A_gradient_256", "dense_deltaW_gradient_256"],
          "steps_per_control": 256, "whole_model_training_or_robot_evaluation": False,
          "real_checkpoint_or_holdout_claimed": False, "production_adoptions": 0}))
    import numpy as np
    import scipy
    import scipy.linalg
    need(len(os.listdir("/proc/self/task")) == 1, "SINGLE_NATIVE_THREAD_AFTER_IMPORT")
    before_runtime = runtime_keys()
    write("RUNTIME.json", json_bytes({"python": sys.version, "python_executable": sys.executable,
          "numpy": np.__version__, "scipy": scipy.__version__, "platform": sys.platform,
          "runtime_key_files": before_runtime, "affinity": sorted(os.sched_getaffinity(0)),
          "thread_environment": {k: os.environ[k] for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")},
          "binding_scope": "Listed source/interpreter/NumPy/SciPy libraries, not a complete OS image",
          "physical_cloud_memory_limit_claimed": False}))
    script = AUTHOR / "examples/minimal_ridge.py"
    globals_ = {"__file__": str(script), "__name__": "__main__", "__package__": None}
    author_start = time.monotonic()
    author_exit = None
    with (OUT / "author.stdout.original.log").open("x") as stdout, (OUT / "author.stderr.original.log").open("x") as stderr:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                exec(compile(script.read_bytes(), str(script), "exec"), globals_)
            except SystemExit as exited:
                author_exit = exited.code
        stdout.flush(); stderr.flush()
        os.fsync(stdout.fileno()); os.fsync(stderr.fileno())
    author_seconds = time.monotonic() - author_start
    need(author_exit == 0 and bool(globals_.get("ok")), "AUTHOR_ORIGINAL_EXAMPLE_FAILED")
    need(all(bool(globals_[x]) for x in ("p1", "p2", "ge", "fam")), "AUTHOR_FOUR_CHECK_GROUPS")
    return finish(np, scipy, globals_, original, source_manifest, before_runtime, author_seconds)


def finish(np, scipy, g, original, source_manifest, before_runtime, author_seconds):
    A, B, Cn, Cg, mu = (g[k] for k in ("A", "B", "Cn", "Cg", "mu"))
    need(A.shape == (4, 24) and B.shape == (16, 4) and Cn.shape == Cg.shape == (24, 24), "AUTHOR_FIXED_SHAPES")
    M = Cn + Cg + mu * np.eye(24)
    BtB = B.T @ B
    lambda_M = float(np.linalg.eigvalsh(M)[-1])
    lambda_B = float(np.linalg.eigvalsh(BtB)[-1])
    need(np.isfinite(lambda_M) and np.isfinite(lambda_B) and min(lambda_M, lambda_B) > 0, "POSITIVE_GD_CURVATURE")
    eta_A, eta_W = 1 / (2 * lambda_M * lambda_B), 1 / (2 * lambda_M)
    initial_W, direct_W = B @ A, B @ g["A1"]
    def metrics(W):
        tn = float(np.trace((W - initial_W) @ Cn @ (W - initial_W).T))
        tg = float(np.trace(W @ Cg @ W.T))
        norm = float(np.sum(W * W))
        return {"new_fidelity_quadratic": tn, "guard_energy_quadratic": tg,
                "squared_frobenius": norm, "same_s1_regularized_objective": tn + tg + mu * norm}
    base_metrics, direct_metrics = metrics(initial_W), metrics(direct_W)
    controls, arrays = {}, {k: g[k] for k in ("A", "B", "Cn", "Cg", "A1", "dWs", "dW_dense", "ss", "Tn", "Tg", "N", "F", "A_o4")}
    for name, factor in (("AlphaEdit_A", g["f_ae"][g["KEY"]][0]), ("RegMean_A", g["f_rm"][g["KEY"]][0])):
        arrays[name] = factor
    for kind in ("fixed_B_A", "dense_deltaW"):
        X = A.copy() if kind == "fixed_B_A" else initial_W.copy()
        eta = eta_A if kind == "fixed_B_A" else eta_W
        history = []
        started = time.monotonic()
        for step in range(257):
            if step % 16 == 0:
                W = B @ X if kind == "fixed_B_A" else X
                history.append({"completed_updates": step, **metrics(W),
                                "distance_to_dense_closed_form": float(np.linalg.norm(W - g["dW_dense"]))})
            if step < 256:
                grad = 2 * BtB @ (X @ M - A @ Cn) if kind == "fixed_B_A" else 2 * (X @ M - initial_W @ Cn)
                X = X - eta * grad
                need(bool(np.all(np.isfinite(X))), "FINITE_GD_UPDATE")
        elapsed = time.monotonic() - started
        final_W = B @ X if kind == "fixed_B_A" else X
        controls[kind] = {"completed_updates": 256, "step_size": eta, "history": history,
                          "final": metrics(final_W), "wall_seconds": elapsed,
                          "update_gradient_evaluations": 256, "backprop_engine_calls": 0,
                          "gradient_object": "Exact float64 quadratic gradient of the same fixed objective",
                          "equal_flop_or_equal_wall_budget_claimed": False}
        arrays[kind + "_final_parameter"] = X
        arrays[kind + "_final_deltaW"] = final_W
    for name, value in arrays.items():
        need(type(value) is np.ndarray and value.dtype == np.dtype("float64")
             and value.size <= 576 and np.all(np.isfinite(value)), "BOUNDED_FINITE_SAVED_ARRAY")
    buffer = io.BytesIO()
    np.savez(buffer, **arrays)
    weights = write("SYNTHETIC_ARRAYS.npz", buffer.getvalue())
    (after_manifest, after_original) = original_sources()
    after_runtime = runtime_keys()
    need(after_manifest == source_manifest and after_original == original and before_runtime == after_runtime, "SOURCE_AND_LISTED_RUNTIME_POSTCHECK")
    need(len(os.listdir("/proc/self/task")) == 1, "FINAL_SINGLE_NATIVE_THREAD")
    result = {"schema": "hepta.alter-public-ridge-gd256.result.v1", "execution_id": EXECUTION_ID,
              "status": "COMPLETED_AUTHOR_EXAMPLE_AND_FIXED_QUADRATIC_CONTROLS",
              "author_source_manifest": source_manifest, "author_example_executions": 1,
              "author_groups": {key: bool(g[key]) for key in ("p1", "p2", "ge", "fam")},
              "author_seconds": author_seconds, "author_P1_dense_factor_gap": float(g["gap"]),
              "author_P1_gradient_norm": float(np.linalg.norm(g["grad"])), "author_rank": int(g["rank"]),
              "author_GE_error": float(g["err"]), "author_GE_terms_relative_error": float(g["err_terms"]),
              "author_GE_branch": g["src"], "author_RM_gap": float(g["rm_gap"]),
              "author_O4_protected_subspace_residual": float(g["o4_res"]),
              "random_protocol": {"seed": 0, "source": "Unmodified author's default_rng and standard_normal calls",
                                  "new_synthetic_draws": True, "production_data_or_labels": False,
                                  "author_random_calls_not_wrapped_or_replaced": True},
              "fixed_objective": {"s": 1, "mu": float(mu), "lambda_max_M": lambda_M, "lambda_max_BtB": lambda_B},
              "initial": base_metrics, "direct": direct_metrics, "gradient_controls": controls,
              "weights_artifact": weights, "saved_array_count": len(arrays),
              "source_and_listed_runtime_unchanged": True,
              "scope": "Public synthetic operator reproduction and fixed quadratic GD controls; not VLA policy, GPT-agent, real checkpoint or heldout quality reproduction",
              "CPU_seconds_prefix": time.process_time(), "wall_seconds_prefix": time.monotonic() - START,
              "whole_model_training_steps": 0, "HIA_native_calls": 0, "production_adoptions": 0,
              "new_market_or_device_actions": 0, "full_REA_or_ALTER_agent_session_reproduced": False}
    result_descriptor = write("RESULT.json", json_bytes(result))
    members = [{"path": p.name, **digest(p.read_bytes())} for p in sorted(OUT.iterdir()) if p.is_file()]
    need(sum(x["bytes"] for x in members) < 4 << 20, "ACTUAL_OUTPUT_TOTAL")
    manifest = write("ARTIFACT_MANIFEST.json", json_bytes({"files": members, "self_and_terminal_excluded": True}))
    need(time.monotonic() - START < 38 and time.process_time() < 29, "SUCCESS_BUDGET")
    write("TERMINAL.json", json_bytes({"execution_id": EXECUTION_ID, "intended_exit_code": 0,
          "result": result_descriptor, "manifest": manifest, "external_exit_still_required": True,
          "all_author_checks": True, "gradient_updates_completed": 512}))
    fd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps({"status": result["status"], "result": result_descriptor, "whole_model_training_steps": 0}), flush=True)
    return 0


if __name__ == "__main__":
    try:
        status = main()
    except BaseException as exc:
        failure = {"execution_id": EXECUTION_ID, "error_type": type(exc).__name__, "message": str(exc)[:2048],
                   "existing_output_prefix_preserved": True, "automatic_retry": False,
                   "external_exit_still_required": True, "wall_seconds_prefix": time.monotonic() - START}
        if OWNED:
            try:
                write("FAILURE.json", json_bytes(failure))
            except BaseException:
                pass
        print(json.dumps(failure), file=sys.stderr, flush=True)
        status = 1
    raise SystemExit(status)

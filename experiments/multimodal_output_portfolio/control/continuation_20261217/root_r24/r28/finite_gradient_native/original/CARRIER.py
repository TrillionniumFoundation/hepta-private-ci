"""Bounded actual-source finite joint-gradient functional qualification.

The old_* control explicitly detaches the new output probability graph.
Actual original model/codec/flow/operator methods run on declared sparse/media
fixtures; no historical model cohort, foundation encoder or quality study runs.
"""
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time

START = time.monotonic()
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-finite-joint-gradient-native-v1")
RUST_BIN = Path("/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin")
MAX_INPUT = 1024 * 1024
MAX_FILE = 2 * 1024 * 1024
LOG_LIMIT = 1024 * 1024
SPOOL_LIMIT = 16 * 1024 * 1024
WORK_SECONDS, PUBLICATION_SECONDS = 180, 200

def need(condition, message):
    if not condition:
        raise ValueError(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def expected(row):
    return {key: row[key] for key in ("bytes", "sha256", "git_blob")}

def canonical(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()

def remaining():
    left = WORK_SECONDS - (time.monotonic() - START)
    need(left > 0, "fixed total work deadline")
    return left

def file_pin(path, limit=64 * 1024 * 1024):
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink() and before.st_size <= limit,
         "ordinary bounded file " + str(path))
    digest = hashlib.sha256()
    git_digest = hashlib.sha1(b"blob " + str(before.st_size).encode() + b"\0")
    count = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            count += len(block)
            need(count <= limit, "streamed file bound")
            digest.update(block)
            git_digest.update(block)
    after = path.lstat()
    need(count == before.st_size and
         (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "stable whole file")
    return {"bytes": count, "sha256": digest.hexdigest(), "git_blob": git_digest.hexdigest()}

def read_regular(path, limit=MAX_FILE):
    before = file_pin(path, limit)
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    need(len(raw) <= limit and pin(raw) == before, "complete bounded read")
    return raw

def verify(path, row):
    actual = file_pin(path)
    need(actual == expected(row), "fixed file identity " + str(path))
    return actual

def write_new(path, raw):
    need(ROOT in path.parents and len(raw) <= MAX_FILE, "private bounded output")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(read_regular(path) == raw, "whole output readback")
    return {"path": str(path.relative_to(ROOT)), **pin(raw)}

def tool_state(path):
    requested = Path(path)
    resolved = requested.resolve(strict=True)
    info = resolved.stat()
    need(stat.S_ISREG(info.st_mode) and os.access(resolved, os.X_OK), "ordinary executable")
    return {"requested": str(requested), "resolved": str(resolved), "mode": stat.S_IMODE(info.st_mode),
            "uid": info.st_uid, "gid": info.st_gid, **file_pin(resolved)}

def capture(label, argv, cwd, timeout=30, environment=None):
    remaining()
    started, process, owned = time.monotonic(), None, True
    outpath, errpath = ROOT / (label + ".stdout"), ROOT / (label + ".stderr")
    row = {"label": label, "argv": argv, "cwd": str(cwd), "timeout_seconds": timeout,
           "timed_out": False, "output_limit_exceeded": False, "issue": None, "returncode": None}
    commands.append(row)
    with outpath.open("xb") as out, errpath.open("xb") as err:
        try:
            process = subprocess.Popen(argv, cwd=cwd, env=os.environ if environment is None else environment,
                stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=True, preexec_fn=child_limits)
            deadline = min(START + WORK_SECONDS, started + timeout)
            while True:
                ended = os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                if any(os.fstat(stream.fileno()).st_size > LOG_LIMIT for stream in (out, err)):
                    row["output_limit_exceeded"] = True
                    break
                if ended is not None:
                    break
                if time.monotonic() >= deadline:
                    row["timed_out"] = True
                    break
                time.sleep(0.01)
        except ChildProcessError as error:
            owned = False
            row["issue"] = {"type": type(error).__name__, "message": str(error)}
        except Exception as error:
            row["issue"] = {"type": type(error).__name__, "message": str(error)}
        finally:
            if process is not None and owned:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                row["returncode"] = process.wait(timeout=3)
    row["wall_seconds"] = time.monotonic() - started
    row["stdout"] = {"path": outpath.name, **file_pin(outpath, SPOOL_LIMIT)}
    row["stderr"] = {"path": errpath.name, **file_pin(errpath, SPOOL_LIMIT)}
    need(not row["issue"] and not row["timed_out"] and not row["output_limit_exceeded"],
         "complete bounded command " + label)
    remaining()
    return row["returncode"], read_regular(outpath, LOG_LIMIT), read_regular(errpath, LOG_LIMIT)

def git(*args):
    argv = ["/usr/bin/git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
            "-c", "core.autocrlf=false", "-c", "core.fsmonitor=false", "-c", "maintenance.auto=false",
            "-c", "gc.auto=0", "-c", "user.name=Hepta Native Fixture",
            "-c", "user.email=native-fixture@example.invalid", "-C", str(ROOT / "after"), *args]
    rc, out, err = capture("git_" + str(len(commands)).zfill(3), argv, ROOT, 15)
    need(rc == 0, "private fixture Git command")
    return out

def changed_paths():
    changed = git("diff", "--name-only", "--no-renames", "-z", "HEAD", "--").split(b"\0")
    new = git("ls-files", "--others", "--exclude-standard", "-z").split(b"\0")
    return sorted(value.decode() for value in set(changed + new) if value)

def source_state(arm):
    return [{"path": row["path"], **verify(ROOT / arm / row["path"], row)}
            for row in cfg["expected_sources"][arm]]

def apply(arm, row):
    path = ROOT / arm / row["path"]
    if row["new"]:
        need(not path.exists() and not path.is_symlink(), "new path absent")
    else:
        verify(path, row["before"])
    body = row["content"].encode()
    need(pin(body) == expected(row), "fixed complete payload")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("xb" if row["new"] else "wb") as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    verify(path, row)

def child_limits():
    for name, soft, hard in (("RLIMIT_AS", 1073741824, 1073741824), ("RLIMIT_CPU", 45, 46),
                            ("RLIMIT_FSIZE", SPOOL_LIMIT, SPOOL_LIMIT), ("RLIMIT_NOFILE", 256, 256),
                            ("RLIMIT_CORE", 0, 0)):
        index = getattr(resource, name)
        old_soft, old_hard = resource.getrlimit(index)
        hard = hard if old_hard == resource.RLIM_INFINITY else min(hard, old_hard)
        soft = min(soft, hard)
        if old_soft != resource.RLIM_INFINITY:
            soft = min(soft, old_soft)
        resource.setrlimit(index, (soft, hard))

def runtime_state():
    rows = []
    for expected_row in cfg["runtime_files"]:
        remaining()
        path = Path(expected_row["path"])
        actual = file_pin(path, 512 * 1024 * 1024)
        need(actual["bytes"] == expected_row["bytes"] and
             actual["sha256"] == expected_row["sha256"], "whole previously observed runtime file")
        rows.append({"path": str(path), **actual})
    return rows


def torch_python_state():
    row = cfg["torch_python"]
    path = Path(row["path"])
    need(path.resolve(strict=True) == path and os.access(path, os.X_OK),
         "previously observed regular private Torch interpreter")
    actual = tool_state(str(path))
    need(actual["bytes"] == row["bytes"] and actual["sha256"] == row["sha256"]
         and actual["mode"] == row["mode"] and actual["uid"] == row["uid"]
         and actual["gid"] == row["gid"], "fixed existing Torch interpreter identity")
    return actual


def source_view(arm):
    return [{"path": row["path"], **file_pin(ROOT / arm / row["path"])}
            for row in cfg["expected_sources"][arm]]


def assert_zero_scope(report):
    for key in ("foundation_encoder_forward_calls", "foundation_encoder_parameter_vjps",
                "R3_diagnostic_calls", "optimizer_calls", "dependency_installations",
                "function_monkeypatches"):
        need(type(report[key]) is int and report[key] == 0, "exact limited method scope " + key)


def run_python(label):
    arm = "after" if label == "after" else "control"
    rc, out, err = capture("python_" + label,
        [cfg["torch_python"]["path"], "-I", "-B", str(ROOT / "WORKER.py"),
         label, pin(raw_input)["sha256"]], ROOT / arm, 45)
    raw_report = read_regular(ROOT / ("python_" + label + ".RESULT.json"))
    report = json.loads(raw_report)
    ids = cfg["python_plans"][label]["tests"]
    expected_rc = 1 if label == "old_negative" else 0
    need(rc == report["worker_exit_code"] == expected_rc, "actual worker semantic exit")
    need(report["phase"] == label and report["arm"] == arm and
         report["input_sha256"] == pin(raw_input)["sha256"], "actual worker input binding")
    need(report["runtime"] == cfg["runtime_expected"], "qualified actual Torch metadata")
    need(report["collected_ids"] == cfg["python_all_ids"] and report["requested_ids"] == ids
         and report["testsRun"] == len(ids), "exact collection and methods run")
    need(len(report["affinity"]) == 1 and report["nice"] >= 15,
         "one-affinity nice15 actual worker")
    for key, requested in (("AS", (1073741824, 1073741824)), ("CPU", (45, 46)),
                           ("FSIZE", (SPOOL_LIMIT, SPOOL_LIMIT)), ("NOFILE", (256, 256)),
                           ("CORE", (0, 0))):
        actual = report["actual_limits"][key]
        need(len(actual) == 2 and all(type(v) is int and 0 <= v <= cap
             for v, cap in zip(actual, requested)), "actual inherited resource ceiling " + key)
    assert_zero_scope(report)
    need(report["historical_model_or_quality_study"] is False and
         report["full_gradient_words_native_hashed_not_copied"] is True,
         "functional-only scope and explicit gradient-copy boundary")
    need(set(report["module_origins"]) == set(cfg["python_modules"]), "whole source-origin map")
    identities = {row["path"]: expected(row) for row in cfg["expected_sources"][arm]}
    compiled = [{"path": row["path"], **expected(row)} for row in cfg["expected_sources"][arm]]
    need(report["compiled_sources"] == compiled, "all seven complete sources actually compiled by selected Python")
    for name, relative in cfg["python_modules"].items():
        origin = report["module_origins"][name]
        need(origin == {"path": str(ROOT / arm / relative), **identities[relative]},
             "actual imported whole module identity " + name)
    lines = out.decode().splitlines()
    need(len(lines) == 1, "one complete worker publication line")
    summary = json.loads(lines[0])
    need(summary == {"phase": label, "report": pin(raw_report), "testsRun": len(ids),
                     "wasSuccessful": label != "old_negative"}, "whole worker result/readback binding")
    events = report["events"]
    need([e["id"] for e in events if e["event"] == "start"] == ids and
         [e["id"] for e in events if e["event"] == "stop"] == ids,
         "all exact methods start and stop")
    need(report["skips"] == report["expected_failures"] == report["unexpected_successes"] == 0
         and not [e for e in events if e["event"] in
                  ("error", "skip", "expected_failure", "unexpected_success", "subtest")],
         "no compilation/runtime/skip errors count as semantic negatives")
    failures = [e for e in events if e["event"] == "failure"]
    if label == "old_negative":
        need(not report["wasSuccessful"] and report["successes"] == 0 and
             report["failures"] == 3 and report["errors"] == 0 and
             [e["id"] for e in failures] == ids, "three actual specified detach failures")
        for event in failures:
            need(event["exception_type"] == "AssertionError" and
                 event["exception_message"] == "TOTAL_PROBABILITY_GRAPH_DETACHED" and
                 'test.fail("TOTAL_PROBABILITY_GRAPH_DETACHED")' in event["traceback"] and
                 "test_finite_joint_gradient.py" in event["traceback"],
                 "synthetic negative reached the exact missing probability-graph assertion")
    else:
        need(report["wasSuccessful"] and report["failures"] == report["errors"] == 0 and
             report["successes"] == len(ids) and not failures and
             [e["id"] for e in events if e["event"] == "success"] == ids,
             "all actual selected methods pass")
    observations = report["observations"]
    need(type(observations) is list and len(observations) == (9 if label == "after" else 2 if label == "old_negative" else 4),
         "all exact functional observations retained")
    first, second = observations[:2]
    need(first["kind"] == "public_catalogue_frozen_before_reference_targets" and
         first["target_or_model_arguments_to_constructor"] == 0 and
         first["TRAIN_or_EVAL_cohort"] is False and first["historical_checkpoint"] is False and
         second["kind"] == "identity_reference_targets_created_after_catalogue",
         "actual declared public fixture frozen before identity-reference target construction")
    names = ["catalogue_" + tag + "." + ext for tag in ("a", "b") for ext in ("txt", "png", "wav", "avi")]
    need([row["path"] for row in first["files"]] == names, "all eight complete emitted original-codec files")
    for row in first["files"]:
        path = ROOT / ("fixture_" + label) / row["path"]
        body = read_regular(path, 32768)
        need(pin(body) == expected(row), "actual emitted full functional media identity")
    need(first["support_bytes"] == 4 * sum(row["bytes"] for row in first["files"]) <= 1024 * 1024,
         "whole repeated four-allocation support byte count")
    expected_support = [[row["sha256"] for row in first["files"][:4]],
                        [row["sha256"] for row in first["files"][4:]]]
    need(first["support_pins"] == [expected_support] * 4, "all declared joint support rows match actual complete bytes")
    need(second["quality"] == cfg["fixture_quality"] and
         second["actual_payoff_Q32"] == cfg["fixture_payoff_Q32"],
         "independent exact original-codec quality and Q32 fixture values")
    need(report["full_graph_call_tallies"] == cfg["functional_call_tallies"][label],
         "all complete one/two-budget graph loops ran with declared source counters")
    if label == "after":
        need([row["kind"] for row in observations[2:]] ==
             ["actual_original_head_and_operator", "public_support_and_exact_cube"] +
             ["complete_actual_finite_graph"] * 4 + ["actual_shared_policy_finite_differences"],
             "actual direct operator, all four full graphs and shared-policy differences")
        direct = observations[2]
        need(direct["all4_heads_zero_and_plus1_checked"] is True and
             direct["exact_expected"] == ["-40", "291"] and direct["missing_dp"] == ["-104", "291"] and
             abs(direct["actual_dy_dp"] + 40 / 291) <= 2e-14, "actual real local dy plus dp derivative")
        for row, pair in zip(observations[4:8], cfg["full_graph_cases"], strict=True):
            need([row["remaining"], row["arm"]] == pair and
                 row["decisions"] == (1 if pair[0] == 1 else 9) and
                 row["joint_edges"] == (9 if pair[0] == 1 else 81) and
                 row["terminal_paths"] == (9 if pair[0] == 1 else 73) and
                 row["external_weight"] == [1, 8] and row["parameter_bytes_unchanged"] is True and
                 row["foundation_encoder_calls"] == 0 and row["embedding_is_only_an_input_leaf"] is True,
                 "same real finite graph and single root weight")
            need(row["full_gradient_words_native_hashed"] is True and row["full_gradient_words_copied"] is False,
                 "full gradients checked natively but not claimed copied")
            need([(p["name"], p["shape"]) for p in row["parameter_comparisons"]] ==
                 [(p["name"], p["shape"]) for p in cfg["selected_parameters"]],
                 "all original shared parameter tensors and one input tensor")
            for got, wanted in zip(row["parameter_comparisons"], cfg["selected_parameters"], strict=True):
                need(0 <= got["max_absolute_error"] <= got["fixed_allowance"] ==
                     2e-7 + 2e-5 * got["max_actual_magnitude"], "original fixed complete-gradient tolerance")
                for key in ("automatic_full_words", "manual_full_words"):
                    need(got[key]["bytes"] == wanted["bytes"] and
                         re.fullmatch("[0-9a-f]{64}", got[key]["sha256"]) and
                         re.fullmatch("[0-9a-f]{40}", got[key]["git_blob"]), "whole native gradient word identity")
            need(set(row["group_magnitudes"]) == set(cfg["nonzero_gradient_groups"]) and
                 all(v > 0 for v in row["group_magnitudes"].values()), "all actual model groups receive credit")
        last = observations[-1]
        need(last["same_parameter_used_at_both_levels"] is True and last["parameter_bytes_restored"] is True
             and last["uniform_F32_error_bound_claimed"] is False, "actual shared-policy finite difference scope")
        expected_fd = [(arm, epsilon) for arm in ("mean", "implicit_cubic_q8over9") for epsilon in (1 / 256, 1 / 1024)]
        need([(r["arm"], r["epsilon"]) for r in last["records"]] == expected_fd,
             "all four fixed native centered differences")
        for row in last["records"]:
            need(abs(row["analytic"]) > 1e-4 and row["fixed_tolerance"] == 2e-5 and
                 row["absolute_error"] == abs(row["centered_difference"] - row["analytic"]) <= 2e-5,
                 "unchanged finite difference guard")
    result["python_" + label] = report
    return report


os.umask(0o077)
need(len(sys.argv) == 2, "fixed input identity argument")
raw_input = sys.stdin.buffer.read(MAX_INPUT + 1)
need(len(raw_input) <= MAX_INPUT and pin(raw_input)["sha256"] == sys.argv[1], "whole bounded input")
cfg = json.loads(raw_input)
need(cfg["schema"] == "hepta.finite-joint-gradient.native-input.v1" and
     cfg["root"] == str(ROOT), "fixed new-family native input")
need(cfg["source_delivery"] == "f27d63209c5601b81c92fa93477acf9b13475961",
     "final complete-gradient source delivery")
need(cfg["limits"] == {
    "work_seconds": 180, "publication_seconds": 200, "H_timeout_seconds": 210,
    "child_wall_seconds": 45, "worker_publication_seconds": 40,
    "child_cpu_soft": 45, "child_cpu_hard": 46,
    "child_address_space_bytes": 1073741824, "H_memory_max_bytes": 536870912,
    "child_file_size": 16777216, "child_open_files": 256,
    "H_cpu_quota_percent": 100, "H_nice": 15}, "fixed bounded Torch profile")
need(not ROOT.exists() and not ROOT.is_symlink(), "fresh private output root")
need(ROOT.parent.is_dir() and ROOT.parent.resolve() == ROOT.parent, "ordinary task parent")
need(not any(name in os.environ for name in ("LD_PRELOAD", "LD_AUDIT")),
     "no unobserved process injection environment")
space = os.statvfs(ROOT.parent)
need(space.f_bavail * space.f_frsize >= 128 * 1024**2 and space.f_favail >= 512,
     "private evidence output capacity")
ROOT.mkdir(mode=0o700)
(ROOT / "tmp").mkdir(mode=0o700)
os.environ.update(TMPDIR=str(ROOT / "tmp"), PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
                  PYTHONHASHSEED="0", PATH="/usr/bin:/bin", LC_ALL="C", UV_OFFLINE="1",
                  CUDA_VISIBLE_DEVICES="", XDG_CACHE_HOME=str(ROOT / "tmp"),
                  TORCHINDUCTOR_CACHE_DIR=str(ROOT / "tmp" / "torchinductor"))
for key in list(os.environ):
    if key.startswith("GIT_") or key in ("RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                                        "RUSTUP_TOOLCHAIN", "RUSTUP_HOME", "CARGO_HOME"):
        del os.environ[key]
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[key] = "1"
os.environ.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_NO_REPLACE_OBJECTS="1",
                  GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0",
                  GIT_AUTHOR_DATE="2000-01-01T00:00:00Z", GIT_COMMITTER_DATE="2000-01-01T00:00:00Z")
sys.dont_write_bytecode = True
import resource, signal, subprocess, traceback
need(sys.platform == "linux" and os.getuid() == os.geteuid() and os.geteuid() != 0,
     "ordinary unprivileged Linux process")
need(hasattr(os, "WNOWAIT") and signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL,
     "exclusive child waiter with default SIGCHLD")
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
available = os.sched_getaffinity(0)
need(bool(available), "at least one inherited CPU")
os.sched_setaffinity(0, {min(available)})
current_nice = os.getpriority(os.PRIO_PROCESS, 0)
if current_nice < 15:
    os.nice(15 - current_nice)
write_new(ROOT / "INPUT.json", raw_input)
commands, exit_code = [], 1
result = {
    "schema": "hepta.finite-joint-gradient.native-result.v1", "input": pin(raw_input),
    "commands": commands, "source_delivery": cfg["source_delivery"],
    "execution_gate_complete": False, "synthetic_control2_positive": False,
    "synthetic_control3_semantic_negative": False, "after5_confirmed": False,
    "formatted_equal_tested": False, "ROOT_acceptance_pending": True,
    "historical_product_counterexample": False,
    "foundation_encoder_forward_calls": 0, "foundation_encoder_parameter_vjps": 0,
    "R3_diagnostic_calls": 0, "optimizer_calls": 0, "package_installs": 0,
    "upstream_refs_changed": False,
    "scope": "Five function methods on the unchanged actual original model/codecs/allocation/preference using explicit sparse and full-byte media fixtures. Full one/two-step mean/NDU probability graphs, shared derivatives and finite differences. No historical checkpoint, TRAIN/EVAL cohort, theta-ball qualification, foundation encoder, optimizer or scientific gain. old_* names denote the explicit detach mutation.",
}

try:
    remaining()
    need(len(cfg["baseline_sources"]) == 5 and len(cfg["support"]) == 5 and
         len(cfg["payloads"]) == 2 and len(cfg["runtime_files"]) == 12,
         "exact five original modules, formatter, adapter/test and observed runtime closure")
    for row in cfg["baseline_sources"] + cfg["support"] + cfg["payloads"] + [cfg["negative_control"]]:
        path = Path(row["path"])
        need(not path.is_absolute() and ".." not in path.parts and path.as_posix() == row["path"]
             and "\\" not in row["path"], "ordinary relative source path")
        need(pin(row["content"].encode()) == expected(row), "input whole source identity")
    result["tools_before"] = {path: tool_state(path) for path in cfg["fixed_tools"]}
    need(result["tools_before"] == cfg["fixed_tools"], "previously qualified formatter tools")
    need(Path(sys.executable).resolve() == Path(cfg["fixed_tools"]["/usr/bin/python3"]["resolved"]),
         "actual fixed carrier interpreter")
    result["torch_python_before"] = torch_python_state()
    result["runtime_files_before"] = runtime_state()
    result["runtime_file_identity_scope"] = (
        "Complete on-disk bytes of the 12 previously observed selected files, before and after. "
        "No /proc mapping/inode attestation or uniform floating-point error proof is inferred."
    )
    original_argv = sys.orig_argv
    need(original_argv.count("-c") == 1, "one actual carrier argument")
    actual_carrier = original_argv[original_argv.index("-c") + 1].encode()
    need(pin(actual_carrier) == expected(cfg["carrier_source"]), "whole actual carrier identity")
    write_new(ROOT / "CARRIER.py", actual_carrier)
    worker = cfg["worker"]["content"].encode()
    need(pin(worker) == expected(cfg["worker"]), "whole actual worker source identity")
    compile(worker, "WORKER.py", "exec", dont_inherit=True)
    write_new(ROOT / "WORKER.py", worker)
    delta_raw = cfg["negative_control_delta"]["content"].encode()
    need(pin(delta_raw) == expected(cfg["negative_control_delta"]), "negative-control delta identity")
    delta = json.loads(delta_raw)
    adapter_row = cfg["payloads"][0]
    need(delta["kind"] == "synthetic_isolated_negative_control_not_historical_product" and
         delta["source"] == expected(adapter_row) and
         delta["control"] == expected(cfg["negative_control"]) and len(delta["edits"]) == 1,
         "explicit synthetic control provenance")
    mutated = adapter_row["content"]
    for edit in delta["edits"]:
        need(mutated.count(edit["before"]) == 1, "unique negative-control preimage")
        mutated = mutated.replace(edit["before"], edit["after"], 1)
    need(mutated == cfg["negative_control"]["content"], "complete negative-control source replay")
    for edit in reversed(delta["edits"]):
        need(mutated.count(edit["after"]) == 1, "unique reverse-control preimage")
        mutated = mutated.replace(edit["after"], edit["before"], 1)
    need(mutated == adapter_row["content"], "complete unchanged source recovered")
    write_new(ROOT / "NEGATIVE_CONTROL_DELTA.json", delta_raw)
    for i, path in enumerate(list(cfg["fixed_tools"]) + [cfg["torch_python"]["path"]]):
        rc, out, err = capture("tool_version_" + str(i), [path, "--version"], ROOT, 10)
        need(rc == 0, "existing tool version; no install or download")
    for row in cfg["baseline_sources"] + cfg["support"] + cfg["payloads"]:
        write_new(ROOT / "original" / row["path"], row["content"].encode())
    write_new(ROOT / "original" / "synthetic_negative_control.py",
              cfg["negative_control"]["content"].encode())
    for arm in ("control", "after"):
        for row in cfg["baseline_sources"]:
            write_new(ROOT / arm / row["path"], row["content"].encode())
    for row in cfg["support"]:
        write_new(ROOT / "after" / row["path"], row["content"].encode())
    git("init", "--quiet", "--template=", "--initial-branch=fixture")
    git("add", "--all")
    git("commit", "--quiet", "-m", "unchanged actual model codec preference allocation and formatting support")
    result["fixture_baseline_commit"] = git("rev-parse", "HEAD").decode().strip()
    result["fixture_baseline_tree"] = git("rev-parse", "HEAD^{tree}").decode().strip()
    need(git("status", "--porcelain=v1", "--untracked-files=all") == b"",
         "clean new private fixture baseline")
    for row in cfg["payloads"]:
        need(row["new"] is True, "new finite joint-law API and its five frozen functional methods")
        apply("after", row)
        apply("control", row)
    apply("control", cfg["negative_control"])
    result["source_before"] = {arm: source_state(arm) for arm in ("control", "after")}
    result["changed_before_tests"] = changed_paths()
    need(result["changed_before_tests"] == sorted(r["path"] for r in cfg["payloads"]),
         "only two new-family source paths in private fixture")
    run_python("old_positive")
    result["synthetic_control2_positive"] = True
    run_python("old_negative")
    result["synthetic_control3_semantic_negative"] = True
    run_python("after")
    result["after5_confirmed"] = True
    result["after_tests"] = {arm: source_state(arm) for arm in ("control", "after")}
    need(result["after_tests"] == result["source_before"], "tests preserve all complete source bytes")
    need(changed_paths() == result["changed_before_tests"], "no test-generated source paths")
    formatter_env = {**os.environ, "PATH": str(RUST_BIN) + os.pathsep +
                     str(Path(cfg["formatter_uv"]).parent) + ":/usr/bin:/bin:/home/qian-qi/.cargo/bin"}
    try:
        rc, out, err = capture("required_fmt", ["/home/qian-qi/.cargo/bin/just", "fmt"],
                              ROOT / "after" / "codex-rs", 30, formatter_env)
        result["format_exit_code"] = rc
    finally:
        result["formatted_sources"], result["format_differences"] = [], []
        for row in cfg["expected_sources"]["after"]:
            post = read_regular(ROOT / "after" / row["path"])
            result["formatted_sources"].append(write_new(ROOT / "formatted" / row["path"], post))
            before = read_regular(ROOT / "original" / row["path"])
            difference = "".join(difflib.unified_diff(
                before.decode().splitlines(keepends=True), post.decode().splitlines(keepends=True),
                fromfile="tested/" + row["path"], tofile="formatted/" + row["path"])).encode()
            result["format_differences"].append(
                write_new(ROOT / "diffs" / (row["path"] + ".diff"), difference))
    need(rc == 0 and
         b"No changed files need formatting. Use --all for a full repository check." in out,
         "actual default formatter has its declared empty selection")
    result["after_fmt"] = {arm: source_view(arm) for arm in ("control", "after")}
    result["formatted_equal_tested"] = result["after_fmt"] == result["after_tests"]
    need(result["formatted_equal_tested"], "all tested sources unchanged by actual formatter; no retest")
    need(changed_paths() == result["changed_before_tests"], "same exact new-family changed paths")
    result["format_scope"] = {
        "actual_just_fmt_exit_zero": True, "selected_paths": [],
        "excluded_changed_paths": result["changed_before_tests"],
        "owning_python_formatter_ran": False, "post_format_tests": 0,
        "basis": "The frozen default selector excludes experiments/ Python. It still ran once.",
    }
    for row in cfg["baseline_sources"] + cfg["support"] + cfg["payloads"]:
        verify(ROOT / "original" / row["path"], row)
    for row in cfg["support"]:
        verify(ROOT / "after" / row["path"], row)
    result["tools_after"] = {path: tool_state(path) for path in cfg["fixed_tools"]}
    result["torch_python_after"] = torch_python_state()
    result["runtime_files_after"] = runtime_state()
    need(result["tools_after"] == result["tools_before"] and
         result["torch_python_after"] == result["torch_python_before"] and
         result["runtime_files_after"] == result["runtime_files_before"],
         "all previously observed tool/runtime selected-file identities unchanged")
    remaining()
    result["execution_gate_complete"], exit_code = True, 0
except BaseException as error:
    result["error"] = {"type": type(error).__name__, "message": str(error)}
    write_new(ROOT / "carrier.stderr", traceback.format_exc().encode())
finally:
    result["wall_seconds_before_publication"] = time.monotonic() - START
    if result["wall_seconds_before_publication"] > WORK_SECONDS:
        result["execution_gate_complete"], exit_code = False, 1
    result["exit_code"] = exit_code
    result["reaped_children_cpu_seconds"] = (resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime +
                                            resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime)
    result["parent_cpu_seconds"] = time.process_time()
    result["parent_actual_affinity"] = sorted(os.sched_getaffinity(0))
    result["parent_actual_nice"] = os.getpriority(os.PRIO_PROCESS, 0)
    result_pin = write_new(ROOT / "RESULT.json", canonical(result))
    published = [p for p in ROOT.iterdir() if p.is_file() and not p.is_symlink()]
    for directory in ("original", "control", "after", "formatted", "diffs",
                      "fixture_old_positive", "fixture_old_negative", "fixture_after"):
        folder = ROOT / directory
        if folder.exists():
            published += [p for p in folder.rglob("*") if p.is_file() and
                          ".git" not in p.relative_to(folder).parts]
    files = [{"path": str(p.relative_to(ROOT)), **file_pin(p, SPOOL_LIMIT)}
             for p in sorted(set(published))]
    manifest = {
        "schema": "hepta.finite-joint-gradient.native-manifest.v1", "files": files,
        "output_total_bytes": sum(r["bytes"] for r in files),
        "publication_wall_seconds": time.monotonic() - START,
        "execution_gate_complete": result["execution_gate_complete"], "prepublication_only": True,
        "originals": "Whole five original modules, new adapter/tests, explicit synthetic detach control/delta, all imported arm files, all three eight-file actual-codec fixture sets, full worker reports, stdout/stderr, actual formatter postimages/diffs and carrier/input retained. Whole parameter gradients are compared and hashed natively but not copied; no claim all gradient tensor bytes were received. Private Git objects and temporary cache directories are outside the evidence manifest.",
        "external_runtime": "Existing Python/Torch/tool binaries are whole-hashed before/after; their multi-hundred-MiB bytes are not copied into this task archive. On-disk identities do not attest loaded mappings or all possible transitive packages.",
        "capture_scope": "Linux default SIGCHLD with exclusive waiter; WNOWAIT retains leader ownership until killpg then final reap. Polling may overshoot the 1MiB log threshold on disk up to inherited 16MiB per-file hard limit. Successful parent reads are bounded cap+1.",
        "not_a_filesystem_quota_or_strong_sandbox_claim": True,
        "terminal_exit_zero_and_complete_H_receipt_still_required": True,
    }
    need(len(files) <= 256 and manifest["output_total_bytes"] <= 32 * 1024**2,
         "bounded whole retained evidence")
    need(manifest["publication_wall_seconds"] <= PUBLICATION_SECONDS, "bounded publication")
    manifest_pin = write_new(ROOT / "MANIFEST.json", canonical(manifest))
    need(time.monotonic() - START <= PUBLICATION_SECONDS, "deadline after manifest fsync")
    print(json.dumps({"root": str(ROOT), "result": result_pin, "manifest": manifest_pin,
          "execution_gate_complete": result["execution_gate_complete"], "exit_code": exit_code},
          sort_keys=True), flush=True)
    need(time.monotonic() - START <= PUBLICATION_SECONDS, "deadline after publication flush")
raise SystemExit(exit_code)

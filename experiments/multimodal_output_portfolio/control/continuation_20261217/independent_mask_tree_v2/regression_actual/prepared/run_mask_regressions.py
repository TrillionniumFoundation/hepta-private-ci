"""Seven fixed mask-regression trees, independent of the one-tree floor process."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import types

START = time.monotonic()
DEADLINE = START + 50
INPUT_CAP = 16 * 1024**2
OUTPUT_CAP = 1024**2
INPUTS = {}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def clock():
    need(time.monotonic() < DEADLINE, "shared 50-second computation deadline")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def parse(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            need(key not in value, "duplicate JSON key")
            value[key] = item
        return value
    def reject(_):
        raise ValueError("nonfinite JSON")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)


def seven(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def read(path, cap, expected=None):
    clock()
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts and path.resolve(strict=True) == path,
         "canonical absolute input without symbolic links")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, "bounded single-link regular input")
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    need(seven(before) == seven(after) == seven(os.stat(path, follow_symlinks=False))
         and len(raw) == before.st_size, "complete stable input")
    row = {"bytes": len(raw), "sha256": sha(raw), "stat": seven(before)}
    if expected is not None:
        need(type(expected["bytes"]) is int and row["bytes"] == expected["bytes"]
             and row["sha256"] == expected["sha256"], "fixed input identity")
    need(INPUTS.setdefault(str(path), row) == row, "same path / same bytes and stat")
    need(sum(item["bytes"] for item in INPUTS.values()) <= INPUT_CAP, "unique input cap")
    return raw


def module(name, raw, path):
    need(name not in sys.modules, "fresh reviewed module name")
    value = types.ModuleType(name)
    value.__file__ = str(path)
    sys.modules[name] = value
    exec(compile(raw, str(path), "exec"), value.__dict__)
    return value


class Output:
    def __init__(self, root):
        self.root = Path(root)
        need(self.root.is_absolute() and self.root.parent.resolve(strict=True) == self.root.parent
             and self.root.name == "run_01", "fresh canonical output")
        self.root.mkdir(mode=0o700, exist_ok=False)
        self.rows, self.reserved = {}, 0

    def write(self, name, raw, cap=65536, final=False):
        need(time.monotonic() < START+58, "bounded publication window")
        if not final:
            clock()
        need(type(raw) is bytes and len(raw) <= cap and "/" not in name
             and name not in self.rows and len(self.rows) < 16, "bounded unique output")
        need(self.reserved+len(raw) <= OUTPUT_CAP-(0 if final else 98304),
             "output byte cap with final reserve")
        self.reserved += len(raw)
        self.rows[name] = {"planned_bytes": len(raw), "write_complete": False}
        fd = os.open(self.root/name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            need(stream.write(raw) == len(raw), "full output write")
            stream.flush()
            os.fsync(stream.fileno())
        self.rows[name].update(write_complete=True, bytes=len(raw), sha256=sha(raw))

    def retained(self):
        need(time.monotonic() < START+58, "bounded output readback")
        rows = {}
        for name, item in self.rows.items():
            path = self.root/name
            if not path.exists():
                rows[name] = {**item, "file_present": False}
                continue
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as stream:
                before = os.fstat(stream.fileno())
                need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                     and before.st_size <= item["planned_bytes"], "bounded retained file")
                raw = stream.read(item["planned_bytes"]+1)
                need(seven(before) == seven(os.fstat(stream.fileno())) ==
                     seven(os.stat(path, follow_symlinks=False)), "retained file stable")
            need(not item["write_complete"] or
                 (len(raw) == item["bytes"] and sha(raw) == item["sha256"]), "saved bytes unchanged")
            rows[name] = {**item, "file_present": True, "bytes": len(raw),
                          "sha256": sha(raw), "stat": seven(before)}
        return rows


def limits():
    need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 3)
         and sys.flags.optimize == 0 and sys.flags.isolated == 1, "fixed isolated Python profile")
    for which, wanted in ((resource.RLIMIT_CPU, (50, 51)), (resource.RLIMIT_FSIZE, (OUTPUT_CAP,)*2)):
        old = resource.getrlimit(which)
        resource.setrlimit(which, tuple(w if p == resource.RLIM_INFINITY else min(w, p)
                                       for p, w in zip(old, wanted)))
    allowed = os.sched_getaffinity(0)
    need(bool(allowed), "nonempty CPU affinity")
    os.sched_setaffinity(0, {min(allowed)})
    def timeout(_signum, _frame):
        raise TimeoutError("fixed mask-regression CPU or wall limit")
    signal.signal(signal.SIGALRM, timeout)
    signal.signal(signal.SIGXCPU, timeout)
    remaining = START+55-time.monotonic()
    need(remaining > 0, "positive alarm remainder")
    signal.setitimer(signal.ITIMER_REAL, remaining)
    for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[name] = "1"
    return sorted(allowed)


def run(args):
    out, hooks, counts = None, [], {}
    report = {"schema": "hepta.independent-mask-regression-execution.v1", "passed": False,
              "fixture_completed": False, "cohort_evaluation_invoked": False,
              "encoder_or_training_invoked": False, "deployment_authority": False}
    try:
        initial_affinity = limits()
        plan_raw = read(args.plan, 65536)
        need(sha(plan_raw) == args.plan_sha256, "fixed plan")
        plan = parse(plan_raw)
        need(plan["schema"] == "hepta.independent-mask-regression-plan.v1"
             and plan["expected_calls"] == {"model_construction": 1, "initial": 7, "head": 532,
                 "policy": 63, "advance": 56, "initialized": 0, "emit": 532, "decode": 532,
                 "quality": 228, "joint_quality": 219, "fixture_evaluate_tree": 3},
             "fixed seven-tree scope and counters")
        own = read(Path(__file__), 65536)
        need(sha(own) == args.source_sha256, "fixed runner source")
        out = Output(Path(plan["task_root"])/"run_01")
        out.write("source.original.py", own)
        out.write("plan.original.json", plan_raw)
        need(sys.executable == plan["python"]["path"], "fixed interpreter path")
        read(Path(sys.executable).resolve(strict=True), 9*1024**2, plan["python"]["resolved_file"])
        runtime_raw = read(plan["runtime_lock"]["path"], 65536, plan["runtime_lock"]["identity"])
        out.write("runtime_lock.original.json", runtime_raw)
        order = ("neural_media_codecs", "neural_media_model", "mask_legacy_tree",
                 "independent_mask_tree", "independent_mask_tree_tests")
        need(set(plan["sources"]) == set(order), "exact five definition sources")
        definitions = {}
        for name in order:
            row = plan["sources"][name]
            raw = read(row["path"], 65536, row["identity"])
            definitions[name] = raw
            out.write(name+".original.py", raw)
        # Every reviewed source is complete and pinned before importing any candidate definition.
        loaded = {name: module(name, definitions[name], plan["sources"][name]["path"]) for name in order}
        codec, model_api = loaded["neural_media_codecs"], loaded["neural_media_model"]
        old_tree, new_tree = loaded["mask_legacy_tree"], loaded["independent_mask_tree"]
        torch = model_api.torch
        need(torch.__version__ == "2.14.1+cpu", "fixed Torch CPU version")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        before_rng = bytes(torch.get_rng_state().tolist())
        out.write("torch_rng_before.u8", before_rng)
        report["runtime"] = {"python": sys.version, "torch": torch.__version__,
                             "initial_affinity": initial_affinity,
                             "actual_affinity": sorted(os.sched_getaffinity(0)),
                             "num_threads": torch.get_num_threads(),
                             "num_interop_threads": torch.get_num_interop_threads(),
                             "outer_memory_limit_required": 1073741824,
                             "as_limit_not_increased": list(resource.getrlimit(resource.RLIMIT_AS))}

        def attach(owner, name, label, forbidden=False):
            original = getattr(owner, name)
            row = counts.setdefault(label, {"attempted": 0, "returned": 0, "raised": 0})
            def observed(*a, **kw):
                clock()
                row["attempted"] += 1
                try:
                    need(not forbidden, "initializer RNG entry is forbidden")
                    answer = original(*a, **kw)
                except BaseException:
                    row["raised"] += 1
                    raise
                row["returned"] += 1
                clock()
                return answer
            hooks.append((owner, name, original))
            setattr(owner, name, observed)

        for name, label in (("__init__", "model_construction"), ("initial", "initial"),
                            ("head", "head"), ("policy", "policy"), ("advance", "advance")):
            attach(model_api.NeuralMedia, name, label)
        attach(model_api.NeuralMedia, "initialized", "initialized", forbidden=True)
        for name in ("emit", "decode", "quality", "joint_quality"):
            attach(codec, name, name)
        attach(old_tree, "evaluate_tree", "fixture_evaluate_tree")
        attach(new_tree, "evaluate_tree", "fixture_evaluate_tree")
        try:
            test_result = loaded["independent_mask_tree_tests"].run(old_tree, new_tree, model_api, codec, torch)
        finally:
            for owner, name, original in reversed(hooks):
                setattr(owner, name, original)
            hooks.clear()
        report["fixture_completed"] = True
        out.write("test_result.json", canonical(test_result), 16384)
        after_rng = bytes(torch.get_rng_state().tolist())
        out.write("torch_rng_after.u8", after_rng)
        need(before_rng == after_rng, "default Torch RNG words unchanged during fixed fixture")
        need(test_result["passed"] is True and test_result["actual_trees"] == 7
             and test_result["actual_heads_and_decodes"] == 532, "original regression result")
        need(all(counts[key] == {"attempted": n, "returned": n, "raised": 0}
                 for key, n in plan["expected_calls"].items()), "actual complete call counts")
        for path, observed in list(INPUTS.items()):
            read(path, observed["bytes"], observed)
        report.update(passed=True, input_and_source_postcheck_passed=True, default_torch_rng_unchanged=True,
                      initialization_rng_entry_calls=counts["initialized"]["attempted"],
                      fixture_scoring_calls=3, fixture_payload_quality_calls=228,
                      fixture_terminal_joint_scores=219, actual_trees=7,
                      all_532_payloads_generated_and_decoded_not_saved_individually=True)
    except BaseException as exc:
        report["error"] = {"type": type(exc).__name__, "message": str(exc)[:1024],
                           "traceback": traceback.format_exc()[-4096:]}
    finally:
        for owner, name, original in reversed(hooks):
            setattr(owner, name, original)
        report["actual_call_observations"] = counts
        report["input_files"] = INPUTS
        usage = resource.getrusage(resource.RUSAGE_SELF)
        report["cost_observed_before_final_publication"] = {
            "wall_seconds": time.monotonic()-START, "cpu_user_seconds": usage.ru_utime,
            "cpu_system_seconds": usage.ru_stime, "peak_rss_bytes": usage.ru_maxrss*1024}
        if out is not None:
            try:
                report["retained_before_report"] = out.retained()
                out.write("verification.json", canonical(report), 65536, final=True)
                out.write("ARTIFACT_MANIFEST.json", canonical({
                    "schema": "hepta.independent-mask-regression-originals.v1",
                    "files": out.retained(), "manifest_excludes_itself": True}), 32768, final=True)
                out.retained()
            except BaseException as exc:
                report["publication_error"] = {"type": type(exc).__name__, "message": str(exc)[:512]}
                report["passed"] = False
        signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps({"passed": report["passed"], "error": report.get("error"),
                      "publication_error": report.get("publication_error"),
                      "output": str(out.root) if out is not None else None}, separators=(",", ":")))
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--source-sha256", required=True)
    raise SystemExit(run(parser.parse_args()))

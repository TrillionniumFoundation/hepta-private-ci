"""Nineteen finite stdlib input-guard cases; no native service or LLM."""
import copy
import hashlib
import json
import os
import platform
import resource
import stat
import struct
import sys
import time
import types
from pathlib import Path

def require(ok, message):
    if not ok:
        raise AssertionError(message)

def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def read_regular(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == os.getuid(), "regular owned single-link input")
        require(before.st_size <= cap, "input byte cap")
        data = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), "input changed during read")
    require(len(data) == before.st_size and len(data) <= cap, "complete bounded input")
    return data

def write_once(path, value):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(canonical(value))
        stream.flush()
        os.fsync(stream.fileno())

def load_module(name, raw, path):
    module = types.ModuleType(name)
    module.__file__ = str(path)
    module.__package__ = name.rpartition(".")[0]
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module

def packages():
    for name in ("pft_guard", "pft_guard.clock_memory_20261231",
                 "pft_guard.integer_mass_bellman_20261231",
                 "pft_guard.integer_mass_bellman_native_20261231"):
        value = types.ModuleType(name)
        value.__path__ = []
        value.__package__ = name
        sys.modules[name] = value

def frame(depth, reason, masses=(1, 1), scale=1, action=0, score=0,
          best=0, observed=0, upper=0, children=None, best_action=None):
    if children is None:
        children = [0xffffffff, 0xffffffff]
    rank = action if action < 2 else 2 + children[0] * (2, 6, 38, 1446)[depth - 1] + children[1]
    return dict(depth=depth, reason=reason, masses=list(masses), scale=scale,
                action=action, rank=rank, children=list(children), score=score,
                best=best, observed=observed, upper=upper,
                best_action=(action if action < 2 else 0) if best_action is None else best_action)

def fixture_bytes(L, frames, prune=False):
    require(L.OUTPUT_BYTES == 106136 and L.FRAME_BYTES == 5184 and L.MAX_NODES == 15
            and L.SCORE_LIMBS == 176 and L.MASS_LIMBS == 132, "fixed ABI extent")
    raw = bytearray(106136)
    def u32(offset, value):
        struct.pack_into("<I", raw, offset, value)
    def unsigned(offset, value, limbs):
        require(type(value) is int and 0 <= value < 1 << (32 * limbs), "fixture unsigned domain")
        raw[offset:offset + 4 * limbs] = value.to_bytes(4 * limbs, "little")
    def signed(offset, value):
        u32(offset, int(value < 0))
        unsigned(offset + 4, abs(value), 176)
    raw[:4] = b"BMO1"
    for offset, value in ((4, 1), (8, 176), (12, 132),
                          (L.OUT_COMMIT, 1), (L.OUT_OVERFLOW, 0),
                          (L.OUT_FIRST, 0), (L.OUT_HORIZON, frames[0]["depth"]),
                          (L.OUT_PRUNE, int(prune))):
        u32(offset, value)
    root = frames[0]
    signed(L.OUT_SCORE, root["score"])
    unsigned(L.OUT_DENOMINATOR, root["scale"], 176)
    for offset, value in ((L.OUT_ACTION, root["action"]), (L.OUT_RANK, root["rank"]),
                          (L.OUT_CHILDREN[0], root["children"][0]),
                          (L.OUT_CHILDREN[1], root["children"][1])):
        u32(offset, value)
    reasons = [r["reason"] for r in frames.values()]
    for offset, value in ((L.OUT_NODES, len(frames)),
                          (L.OUT_KERNELS, 2 * sum(r in (6, 7) for r in reasons)),
                          (L.OUT_UPPER_STOPS, reasons.count(3)),
                          (L.OUT_ZERO_MASS, reasons.count(1)),
                          (L.OUT_ZERO_GAMMA, sum(r in (4, 5) for r in reasons))):
        u32(offset, value)
    for index, row in frames.items():
        base = L.NODE_BASE + index * L.FRAME_BYTES
        for offset, value in ((L.FRAME_VISITED, 1), (L.FRAME_FIRST, 0),
                              (L.FRAME_DEPTH, row["depth"]), (L.FRAME_REASON, row["reason"]),
                              (L.FRAME_ACTION, row["action"]), (L.FRAME_RANK, row["rank"]),
                              (L.FRAME_BEST_ACTION, row["best_action"]),
                              (L.FRAME_CHILDREN[0], row["children"][0]),
                              (L.FRAME_CHILDREN[1], row["children"][1])):
            u32(base + offset, value)
        for offset, value in zip(L.FRAME_MASS, row["masses"]):
            unsigned(base + offset, value, 132)
        unsigned(base + L.FRAME_TOTAL, sum(row["masses"]), 132)
        unsigned(base + L.FRAME_SCALE, row["scale"], 176)
        for offset, name in ((L.FRAME_SCORE, "score"), (L.FRAME_BEST, "best"),
                             (L.FRAME_OBSERVED, "observed"), (L.FRAME_UPPER, "upper")):
            signed(base + offset, row[name])
    return bytes(raw)

def parser_fixtures():
    d2 = (1 << 16) ** 2
    positive = [
        ("reason1", {0: frame(3, 1, (0, 0), scale=d2**3)}, False),
        ("reason2", {0: frame(0, 2)}, False),
        ("reason3", {0: frame(1, 3, scale=2*d2, score=4*d2, best=4*d2, upper=2*d2)}, True),
        ("reason4", {0: frame(1, 4, scale=d2, action=2, best=-2*d2, children=[0, 0])}, False),
        ("reason5", {0: frame(1, 5, scale=d2, score=2*d2, best=2*d2)}, False),
        ("reason6", {
            0: frame(1, 6, scale=d2, action=2, score=2*d2, best=d2, observed=2*d2, upper=2*d2, children=[0, 1]),
            1: frame(0, 2, (d2, 0), score=d2, best=d2),
            2: frame(0, 2, (0, d2), action=1, score=d2, best=d2)}, False),
        ("reason7", {
            0: frame(1, 7, scale=2*d2, score=4*d2, best=4*d2, observed=2*d2, upper=2*d2),
            1: frame(0, 2, (d2, 0), score=d2, best=d2),
            2: frame(0, 2, (0, d2), score=d2, best=d2)}, False)
    ]
    negative = [
        ("zero_mass_reason_nonzero_mass", {0: frame(0, 1)}, False),
        ("zero_mass_reason_action_one", {0: frame(3, 1, (0, 0), scale=d2**3, action=1)}, False),
        ("horizon_reason_at_depth_three", {0: frame(3, 2)}, False),
        ("upper_reason_at_depth_zero", {0: frame(0, 3)}, True),
        ("upper_reason_without_prune", copy.deepcopy(positive[2][1]), False),
        ("upper_reason_observation", {0: frame(1, 3, scale=2*d2, action=2, best=4*d2, upper=2*d2, children=[0, 0])}, True),
        ("zero_discount_terminal_observation", {0: frame(1, 5, scale=d2, action=2, best=2*d2, children=[0, 0])}, False),
        ("expanded_terminal_observation", copy.deepcopy(positive[6][1]), False)
    ]
    negative[-1][1][0].update(action=2, rank=2, children=[0, 0], score=2*d2)
    return positive, negative

def main():
    started, cpu_started = time.monotonic(), time.process_time()
    require(len(sys.argv) == 4, "protocol, external SHA, output")
    protocol_path = Path(sys.argv[1])
    root = protocol_path.parent
    require(root.is_absolute() and root.resolve() == root, "canonical source directory")
    protocol_raw = read_regular(protocol_path, 65536)
    require(pin(protocol_raw)["sha256"] == sys.argv[2], "external protocol SHA")
    protocol = json.loads(protocol_raw)
    require(protocol["schema"] == "pft.hcsn.input-guard-qualified-run.v1", "protocol schema")
    out = Path(sys.argv[3])
    require(out == root / "actual_attempt1" and out.is_dir() and not out.is_symlink(), "owned new output directory")
    host = protocol["host"]
    executable = Path(sys.executable).resolve(strict=True)
    require(str(executable) == host["resolved_executable"], "fixed Python executable")
    require(pin(executable.read_bytes()) == host["executable_identity"], "Python executable bytes")
    require(platform.python_version() == host["python_version"] and sys.version == host["python_full"], "Python patch build")
    require(platform.machine() == host["machine"] and sys.platform == "linux" and os.getuid() == host["uid"], "host shape")
    require(hashlib.sha256(Path("/etc/machine-id").read_bytes()).hexdigest() == host["machine_id_sha256"], "host identity")
    limits = {"CPU": resource.getrlimit(resource.RLIMIT_CPU), "AS": resource.getrlimit(resource.RLIMIT_AS),
              "FSIZE": resource.getrlimit(resource.RLIMIT_FSIZE), "NOFILE": resource.getrlimit(resource.RLIMIT_NOFILE),
              "CORE": resource.getrlimit(resource.RLIMIT_CORE)}
    require({k: list(v) for k, v in limits.items()} == protocol["limits"], "actual inherited limits")
    require(sorted(os.sched_getaffinity(0)) == protocol["affinity"] and os.getpriority(os.PRIO_PROCESS, 0) == 15, "actual CPU and nice")
    sources = {}
    for name, identity in protocol["sources"].items():
        require(name == Path(name).name, "flat source name")
        raw = read_regular(root / name, 65536)
        require(pin(raw) == identity, "frozen source " + name)
        sources[name] = raw
    require(set(sources) == {"candidate_model.py", "candidate_raw.py", "original_raw.py", "compiler.py", "layout.py", "qualify_guards.py", "run_once.py"}, "exact source roster")
    counts = dict(cases_attempted=0, cases_validated=0, clock_roundtrip=0, clock_oversize=0,
                  parser_positive=0, parser_negative=0, candidate_clock_restore_calls=0,
                  candidate_parser_calls=0, original_parser_calls=0,
                  explicit_Gene_instances=0, restored_Gene_instances=0,
                  explicit_Memory_instances=0, restored_Memory_instances=0,
                  explicit_Sample_instances=0, restored_Sample_instances=0)
    rows = []
    result = {"schema": "pft.hcsn.input-guard-qualification-result.v1", "status": "STARTED",
              "protocol_sha256": sys.argv[2], "pid": os.getpid(), "parent_pid": os.getppid(),
              "scope": "finite stdlib guards; no native call, LLM, Gram or production adoption",
              "native_calls": 0, "LLM_loads": 0, "LLM_forwards": 0, "Gram_calls": 0,
              "actual_limits": {k: list(v) for k, v in limits.items()},
              "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0)}
    ledger = (out / "CASE_EVENTS.jsonl").open("xb")
    def event(value):
        ledger.write(canonical(value))
        ledger.flush()
        os.fsync(ledger.fileno())
    def run_case(name, category, function):
        counts["cases_attempted"] += 1
        event({"event": "STARTED", "case": name, "attempted": counts["cases_attempted"]})
        detail = function()
        counts["cases_validated"] += 1
        counts[category] += 1
        row = {"case": name, "category": category, "status": "PASSED", "details": detail}
        rows.append(row)
        event({"event": "VALIDATED", "case": name, "validated": counts["cases_validated"], "details": detail})
    context = {}
    try:
        packages()
        prefix = "pft_guard."
        load_module(prefix + "integer_mass_bellman_20261231.compiler", sources["compiler.py"], root / "compiler.py")
        L = load_module(prefix + "integer_mass_bellman_native_20261231.layout", sources["layout.py"], root / "layout.py")
        original = load_module(prefix + "integer_mass_bellman_native_20261231.raw_original", sources["original_raw.py"], root / "original_raw.py")
        candidate = load_module(prefix + "integer_mass_bellman_native_20261231.raw_candidate", sources["candidate_raw.py"], root / "candidate_raw.py")
        model = load_module(prefix + "clock_memory_20261231.model", sources["candidate_model.py"], root / "candidate_model.py")
        def gene_roundtrip():
            gene = model.Gene(4096, 16, "\0" * 128, 4294967294, 4294967295, "\0" * 128)
            counts["explicit_Gene_instances"] += 1
            raw = gene.dumps()
            require(len(raw) <= 1050648 < model.MAX_SERIALIZED_BYTES == 2097152, "legal gene byte upper bound")
            counts["candidate_clock_restore_calls"] += 1
            restored = model.restore_gene(raw, expected_identity=hashlib.sha256(raw).hexdigest())
            counts["restored_Gene_instances"] += 1
            require(restored == gene and restored.dumps() == raw, "exact canonical gene roundtrip")
            context["gene"] = gene
            return {"input": pin(raw), "slots": 4096, "channels": 16, "words": 65536, "label_ascii_chars_each": 128}
        run_case("clock_max_gene", "clock_roundtrip", gene_roundtrip)

        def state_roundtrip():
            gene = context["gene"]
            samples = []
            for i in range(4096):
                samples.append(model.Sample((1 << 63) - 1 - i, tuple([-2147483648] * 16), "0" * 64))
                counts["explicit_Sample_instances"] += 1
            state = model.Memory(gene, tuple(samples))
            counts["explicit_Memory_instances"] += 1
            raw = state.dumps()
            require(len(raw) <= 1257605 < model.MAX_SERIALIZED_BYTES, "legal state byte upper bound")
            counts["candidate_clock_restore_calls"] += 1
            restored = model.restore(gene, raw, expected_state=hashlib.sha256(raw).hexdigest(), expected_cursor=(1 << 63) - 1)
            counts["restored_Memory_instances"] += 1
            counts["restored_Sample_instances"] += len(restored.rows)
            require(restored == state and restored.dumps() == raw, "exact canonical state roundtrip")
            return {"input": pin(raw), "rows": 4096, "words": 65536, "cursor": (1 << 63) - 1}
        run_case("clock_max_state", "clock_roundtrip", state_roundtrip)

        def oversize(which):
            raw = b"x" * (model.MAX_SERIALIZED_BYTES + 1)
            seen = {"module_sha_calls": 0, "json_loads_calls": 0}
            old_sha, old_loads = model.sha, model.json.loads
            def sha_sentinel(value):
                seen["module_sha_calls"] += 1
                raise AssertionError("oversize reached module SHA")
            def loads_sentinel(*args, **kwargs):
                seen["json_loads_calls"] += 1
                raise AssertionError("oversize reached JSON parser")
            model.sha, model.json.loads = sha_sentinel, loads_sentinel
            rejected = False
            try:
                counts["candidate_clock_restore_calls"] += 1
                if which == "gene":
                    model.restore_gene(raw, expected_identity="0" * 64)
                else:
                    model.restore(context["gene"], raw, expected_state="0" * 64, expected_cursor=None)
            except ValueError:
                rejected = True
            finally:
                model.sha, model.json.loads = old_sha, old_loads
            require(rejected and seen == {"module_sha_calls": 0, "json_loads_calls": 0}, "early oversize rejection")
            return {"input": pin(raw), "rejected": True, **seen,
                    "digest_note": "fixture identity computed separately after restored entrypoints; instrumented entry SHA/JSON not called"}
        run_case("clock_oversize_gene", "clock_oversize", lambda: oversize("gene"))
        run_case("clock_oversize_state", "clock_oversize", lambda: oversize("state"))
        positive, negative = parser_fixtures()
        require(len(positive) == 7 and len(negative) == 8, "fixed parser case roster")
        for name, frames, prune in positive:
            def accepted(frames=frames, prune=prune):
                raw = fixture_bytes(L, frames, prune)
                counts["candidate_parser_calls"] += 1
                parsed = candidate.parse_output(raw)
                require(parsed["nodes"][0]["reason"] == frames[0]["reason"] and parsed["depth"] == frames[0]["depth"], "positive branch identity")
                require(parsed["answer"]["scaled_value"] == frames[0]["score"] and parsed["counters"]["nodes"] == len(frames), "positive root and extent")
                return {"input": pin(raw), "root_reason": frames[0]["reason"],
                        "root_depth": frames[0]["depth"], "returned_nodes": len(parsed["nodes"])}
            run_case("parser_accept_" + name, "parser_positive", accepted)
        for name, frames, prune in negative:
            def rejected(name=name, frames=frames, prune=prune):
                raw = fixture_bytes(L, frames, prune)
                old_witness = None
                if name == "horizon_reason_at_depth_three":
                    counts["original_parser_calls"] += 1
                    old = original.parse_output(raw)
                    require(old["depth"] == 3 and old["nodes"][0]["reason"] == 2, "original parser counterexample witness")
                    old_witness = {"accepted": True, "depth": old["depth"], "reason": old["nodes"][0]["reason"]}
                counts["candidate_parser_calls"] += 1
                error = None
                try:
                    candidate.parse_output(raw)
                except ValueError as exc:
                    error = str(exc)
                require(error == "reason conflicts with returned frame or query fields", "specific new reason guard")
                return {"input": pin(raw), "rejected": True, "error": error, "original_parser_witness": old_witness}
            run_case("parser_reject_" + name, "parser_negative", rejected)
        require(counts["cases_attempted"] == counts["cases_validated"] == 19, "complete planned qualification")
        require(counts["candidate_clock_restore_calls"] == 4 and counts["candidate_parser_calls"] == 15 and counts["original_parser_calls"] == 1, "exact API call count")
        require((counts["explicit_Gene_instances"], counts["restored_Gene_instances"],
                 counts["explicit_Memory_instances"], counts["restored_Memory_instances"],
                 counts["explicit_Sample_instances"], counts["restored_Sample_instances"]) ==
                (1, 1, 1, 1, 4096, 4096), "finite Clock object counts")
        result["status"] = "PASSED"
    except BaseException as exc:
        result["status"] = "FAILED"
        result["failure"] = {"type": type(exc).__name__, "message": str(exc)[:1024]}
        try:
            event({"event": "FAILED", "counts": counts, "failure": result["failure"]})
        except BaseException as write_error:
            result["failure_event_write_error"] = type(write_error).__name__
    finally:
        ledger.close()
    source_bookends = True
    try:
        for name, identity in protocol["sources"].items():
            require(pin(read_regular(root / name, 65536)) == identity, "source bookend " + name)
        require(read_regular(protocol_path, 65536) == protocol_raw, "protocol bookend")
    except BaseException as exc:
        source_bookends = False
        result["status"] = "FAILED"
        result["bookend_error"] = {"type": type(exc).__name__, "message": str(exc)[:512]}
    forbidden = [name for name in sys.modules if name == "torch" or name.startswith("torch.")
                 or name == "numpy" or name.startswith("numpy.")
                 or name.endswith(".adapter") or name.endswith(".build")]
    if forbidden:
        result["status"] = "FAILED"
    result.update(counts=counts, cases=rows, source_bookends_match=source_bookends,
                  forbidden_modules=forbidden,
                  ledger_identity=pin(read_regular(out / "CASE_EVENTS.jsonl", 1 << 20)),
                  entry_cpu_seconds_before_result=time.process_time() - cpu_started,
                  entry_wall_seconds_before_result=time.monotonic() - started,
                  max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  loaded_scientific_modules=sorted(name for name in sys.modules if name.startswith("pft_guard.") and not hasattr(sys.modules[name], "__path__")))
    try:
        write_once(out / "RESULT.json", result)
    except BaseException as exc:
        print(json.dumps({"status": "RESULT_IO_FAILED", "counts": counts, "error": type(exc).__name__}, sort_keys=True), file=sys.stderr)
        return 2
    print(json.dumps({"status": result["status"], "counts": counts, "result_identity": pin(canonical(result))}, sort_keys=True))
    return 0 if result["status"] == "PASSED" else 1

if __name__ == "__main__":
    raise SystemExit(main())

"""Bounded local owner for the frozen registered polytope allocator and saved verifier."""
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

SOURCE_SHA = "a7bc93e783196b2602adb39a38948c7c1cea81935db0c1fb062eb07593c5179d"
INPUT_SHA = "5ea24d031dd713f819b24a3b19c1665e2ebc57684bda145aa9092ba90d59890c"
MAX_FILE, MAX_TOTAL, MAX_NAMES = 8 << 20, 96 << 20, 352
MATH_FILE, MATH_TOTAL, MATH_NAMES = 1 << 20, 64 << 20, 288
METADATA_TOTAL, METADATA_NAMES = 32 << 20, 64


def need(ok, message):
    if ok is not True:
        raise ValueError(message)


def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False,
                       separators=(",", ":")) + "\n").encode()


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def token(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink]


def read(path, cap=MAX_FILE):
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
             "bounded regular single-link input")
        data = bytearray()
        while True:
            part = os.read(fd, 65536)
            if not part:
                break
            data.extend(part)
            need(len(data) <= cap, "read cap")
        need(token(before) == token(os.fstat(fd)) and len(data) == before.st_size, "stable full read")
        return bytes(data), token(before)
    finally:
        os.close(fd)


def source_snapshot(root):
    raw, t = read(root / "SOURCE_MANIFEST.json", 65536)
    need(pin(raw)["sha256"] == SOURCE_SHA, "frozen polytope allocator source manifest")
    manifest = json.loads(raw)
    rows = manifest["files"]
    expected = {r["path"]: {"bytes": r["bytes"], "sha256": r["sha256"]} for r in rows}
    expected["SOURCE_MANIFEST.json"] = pin(raw)
    paths = list(root.rglob("*"))
    need(all(not p.is_symlink() and (p.is_file() or p.is_dir()) for p in paths), "source has no symlinks or special files")
    actual = {str(p.relative_to(root)) for p in paths if p.is_file()}
    need(actual == set(expected) and len(actual) == 15, "exact polytope allocator source namespace")
    result = {}
    for name, value in expected.items():
        body, state = read(root / name)
        need(pin(body) == value, "every complete source body")
        result[name] = {"pin": pin(body), "token": state}
    return result


class Clock:
    def __init__(self):
        self.started = time.monotonic_ns()
        self.deadline = None
        self.phase = "initialization"
        self.alarm = None

    def setup(self):
        for s in (signal.SIGALRM, signal.SIGXCPU, signal.SIGXFSZ):
            signal.signal(s, self.expired)
        remaining = self.started + 120_000_000_000 - time.monotonic_ns()
        if remaining <= 0:
            self.close()
            raise TimeoutError("work deadline expired during owner setup")
        signal.setitimer(signal.ITIMER_REAL, remaining / 1_000_000_000)
        resource.setrlimit(resource.RLIMIT_CPU, (90, 120))
        resource.setrlimit(resource.RLIMIT_AS, (768 << 20, 768 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        affinity = os.sched_getaffinity(0)
        need(bool(affinity), "available CPU")
        os.sched_setaffinity(0, {min(affinity)})
        if os.getpriority(os.PRIO_PROCESS, 0) < 15:
            os.setpriority(os.PRIO_PROCESS, 0, 15)

    def hard(self, _signal, _frame):
        os._exit(124)

    def close(self):
        now = time.monotonic_ns()
        bound = min(self.started + 150_000_000_000, now + 30_000_000_000)
        self.deadline = bound if self.deadline is None else min(bound, self.deadline)
        for s in (signal.SIGALRM, signal.SIGXCPU, signal.SIGXFSZ):
            signal.signal(s, self.hard)
        remaining = self.deadline - time.monotonic_ns()
        if remaining <= 0:
            os._exit(124)
        signal.setitimer(signal.ITIMER_REAL, remaining / 1_000_000_000)

    def expired(self, signum, _frame):
        phase = self.phase
        self.close()
        self.alarm = {"signal": int(signum), "phase": phase,
                      "elapsed_ns": time.monotonic_ns() - self.started}
        raise TimeoutError("polytope allocator owner work limit")

    def work(self):
        if self.deadline is not None or time.monotonic_ns() - self.started >= 120_000_000_000:
            self.close()
            raise TimeoutError("no new arithmetic after deadline")


def sync_directory(path):
    fd = os.open(str(path), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Output:
    def __init__(self, root):
        self.root = root
        root.mkdir(parents=False, exist_ok=False)
        sync_directory(root.parent)
        (root / "math").mkdir()
        sync_directory(root)
        (root / "math/cases").mkdir()
        sync_directory(root / "math")
        self.reserved = (0, frozenset(), 0, 0, 0, 0)
        self.complete = {}

    def put(self, name, raw):
        need(type(name) is str and not name.startswith("/") and
             all(x not in ("", ".", "..") for x in name.split("/")) and len(name.split("/")) <= 3
             and len(name.encode("utf-8")) <= 256,
             "relative artifact name")
        need(type(raw) is bytes and len(raw) <= MAX_FILE, "complete artifact cap")
        total, names, math_bytes, math_count, meta_bytes, meta_count = self.reserved
        need(name not in names and len(names) < MAX_NAMES and total + len(raw) <= MAX_TOTAL,
             "nonrefundable output cap")
        if name.startswith("math/"):
            need(len(raw) <= MATH_FILE and math_count < MATH_NAMES and math_bytes + len(raw) <= MATH_TOTAL,
                 "registered mathematical output caps")
            math_bytes, math_count = math_bytes + len(raw), math_count + 1
        else:
            need(meta_count < METADATA_NAMES and meta_bytes + len(raw) <= METADATA_TOTAL,
                 "separate full failure and metadata reserve")
            meta_bytes, meta_count = meta_bytes + len(raw), meta_count + 1
        self.reserved = (total + len(raw), names | {name}, math_bytes, math_count, meta_bytes, meta_count)
        fd = os.open(str(self.root / name), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            at = 0
            while at < len(raw):
                written = os.write(fd, raw[at:at + 65536])
                need(written > 0, "write made progress")
                at += written
            os.fsync(fd)
        finally:
            os.close(fd)
        check, _ = read(self.root / name)
        need(check == raw, "durable complete byte readback")
        sync_directory((self.root / name).parent)
        self.complete[name] = pin(raw)
        return self.complete[name]


def inventory(root):
    files = {}
    total = 0
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(), "no symlinks in retained namespace")
        need(p.is_file() or p.is_dir(), "no special retained files")
        if p.is_file():
            raw, state = read(p)
            total += len(raw)
            need(total <= MAX_TOTAL and len(files) < MAX_NAMES, "retained namespace cap")
            files[str(p.relative_to(root))] = {"pin": pin(raw), "token": state}
    return files



def parse(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            need(k not in result, "duplicate metadata key")
            result[k] = v
        return result
    def reject(_):
        raise ValueError("metadata floats and nonfinite constants forbidden")
    return json.loads(raw, object_pairs_hook=pairs, parse_float=reject, parse_constant=reject)


def parent_check(root, observation, source_sha, owner_sha, current_source):
    need(type(observation) is dict and set(observation) == {
        "exit_code", "receipt", "output_manifest", "stdout_path", "stderr_path"}, "parent observation fields")
    need(type(observation["exit_code"]) is int and observation["exit_code"] == 0, "root observed exit0")
    before = inventory(root)
    receipt_raw, _ = read(root / "RECEIPT.json")
    manifest_raw, _ = read(root / "OUTPUT_MANIFEST.json")
    receipt, manifest = parse(receipt_raw), parse(manifest_raw)
    need(encode(pin(receipt_raw)) == encode(observation["receipt"]) and
         encode(pin(manifest_raw)) == encode(observation["output_manifest"]), "observed parent final pins")
    need(receipt["passed"] is True and receipt["mode"] == "producer" and
         receipt["source_manifest_sha256"] == source_sha and receipt["owner_sha256"] == owner_sha,
         "parent success and code identity")
    need(encode(receipt["output_manifest"]) == encode(pin(manifest_raw)), "receipt manifest binding")
    expected = set(manifest["files"]) | {"RECEIPT.json", "OUTPUT_MANIFEST.json"}
    need(set(before) == expected, "full successful parent namespace")
    for name, expected_pin in manifest["files"].items():
        need(encode(before[name]["pin"]) == encode(expected_pin), "all complete parent bytes")
    for name in ("SOURCE_BEFORE.json", "SOURCE_AFTER.json"):
        body, _ = read(root / name)
        need(encode(parse(body)) == encode(current_source), "parent and current full source generation")
    process_raw, _ = read(root / "PROCESS.json")
    process = parse(process_raw)
    need(process["status"] == "COMPLETE" and process["mode"] == "producer" and
         encode(pin(process_raw)) == encode(receipt["process"]), "parent process final state")
    stdout, _ = read(Path(observation["stdout_path"]), 1 << 20)
    stderr, _ = read(Path(observation["stderr_path"]), 1 << 20)
    need(stderr == b"" and encode(parse(stdout)) == encode(receipt), "complete parent logs")
    return before


def main():
    parser = argparse.ArgumentParser()
    for key in ("mode", "source", "out", "review", "review-sha", "owner-sha"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--producer")
    args = parser.parse_args()
    clock, output = Clock(), None
    arithmetic_encode = None
    try:
        clock.setup()
        owner_path = Path(__file__).resolve()
        owner_raw, _ = read(owner_path)
        need(args.mode in ("producer", "reader") and pin(owner_raw)["sha256"] == args.owner_sha,
             "registered mode and owner source")
        source, out = Path(args.source), Path(args.out)
        need(source.is_absolute() and str(source) == str(source.resolve()) and out.is_absolute()
             and str(out) == str(out.resolve()) and source != out and source not in out.parents
             and out not in source.parents, "disjoint canonical source and output")
        if args.producer:
            parent = Path(args.producer)
            need(parent.is_absolute() and str(parent) == str(parent.resolve()) and
                 out != parent and parent not in out.parents and out not in parent.parents,
                 "disjoint saved producer and reader output")
        output = Output(out)
        review_raw, _ = read(Path(args.review), 65536)
        need(pin(review_raw)["sha256"] == args.review_sha, "exact root review")
        review = parse(review_raw)
        need(set(review) == {"schema", "approved", "mode", "source_manifest_sha256",
                             "owner_sha256", "parent_observation"} and
             review["schema"] == "ndu.polytope4.root-review.v1" and review["approved"] is True and
             review["mode"] == args.mode and review["source_manifest_sha256"] == SOURCE_SHA and
             review["owner_sha256"] == args.owner_sha, "explicit source and owner review")
        before = source_snapshot(source)
        original_input, _ = read(source / "FIXED_INPUTS.json", 65536)
        need(pin(original_input)["sha256"] == INPUT_SHA, "original fixed input")
        output.put("ROOT_REVIEW.original.json", review_raw)
        output.put("OWNER.original.py", owner_raw)
        output.put("SOURCE_BEFORE.json", encode(before))
        clock.phase = args.mode + ":math"
        if args.mode == "producer":
            need(args.producer is None and review["parent_observation"] is None, "producer separation")
            sys.path.insert(0, str(source / "source"))
            import polytope_allocator
            arithmetic_encode = polytope_allocator.encode
            def put(name, raw):
                clock.work()
                clock.phase = "producer:emit:" + name
                need(len(raw) <= MATH_FILE, "registered mathematical single-file cap")
                output.put("math/" + name, raw)
                clock.phase = "producer:next-evaluation"
            result = polytope_allocator.produce_registered(original_input, put, clock.work)
            summary = {"counts": result["result"]["counts"],
                       "optimization_status": result["result"]["status"],
                       "retained_after_result": result["retained_after_result"]}
        else:
            need(args.producer is not None, "saved producer required")
            parent_before = parent_check(parent, review["parent_observation"], SOURCE_SHA, args.owner_sha, before)
            sys.path.insert(0, str(source / "saved"))
            import verify_polytope
            def saved_read(name):
                clock.work()
                clock.phase = "reader:" + name
                raw, state = read(parent / "math" / name, MATH_FILE)
                need(encode({"pin": pin(raw), "token": state}) == encode(parent_before["math/" + name]),
                     "stable full saved math original")
                return raw
            names = [name[len("math/"):] for name in parent_before if name.startswith("math/")]
            summary = verify_polytope.verify_registered(original_input, saved_read, names, clock.work)
            need(encode(inventory(parent)) == encode(parent_before), "complete parent unchanged after read")
            output.put("PRODUCER_FULL_OBSERVATION.json", encode(parent_before))
        clock.phase = "close"
        clock.close()
        after = source_snapshot(source)
        need(encode(after) == encode(before) and read(owner_path)[0] == owner_raw, "all source unchanged")
        output.put("SOURCE_AFTER.json", encode(after))
        output.put("SUMMARY.json", encode(summary))
        usage = resource.getrusage(resource.RUSAGE_SELF)
        process = {"schema": "ndu.polytope4.local-process.v1", "mode": args.mode, "status": "COMPLETE",
                   "source_manifest_sha256": SOURCE_SHA, "owner_sha256": args.owner_sha,
                   "elapsed_ns": time.monotonic_ns() - clock.started,
                   "user_cpu_seconds_hex": usage.ru_utime.hex(), "system_cpu_seconds_hex": usage.ru_stime.hex(),
                   "maxrss_linux_KiB": usage.ru_maxrss, "pid": os.getpid(), "argv": sys.argv,
                   "interpreter": sys.executable, "python": sys.version, "cwd": os.getcwd(),
                   "resources": {"cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                                 "as": list(resource.getrlimit(resource.RLIMIT_AS)),
                                 "fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                                 "nofile": list(resource.getrlimit(resource.RLIMIT_NOFILE)),
                                 "affinity": sorted(os.sched_getaffinity(0)),
                                 "nice": os.getpriority(os.PRIO_PROCESS, 0)}}
        output.put("PROCESS.json", encode(process))
        need(output.reserved[:2] == (sum(v["bytes"] for v in output.complete.values()), frozenset(output.complete)),
             "no unreported partial reservation")
        manifest = {"schema": "ndu.polytope4.local-outputs.v1", "files": dict(output.complete)}
        manifest_pin = output.put("OUTPUT_MANIFEST.json", encode(manifest))
        receipt = {"schema": "ndu.polytope4.local-receipt.v1", "mode": args.mode, "passed": True,
                   "source_manifest_sha256": SOURCE_SHA, "owner_sha256": args.owner_sha,
                   "output_manifest": manifest_pin, "process": output.complete["PROCESS.json"],
                   "summary": output.complete["SUMMARY.json"], "runtime": "local", "H_execution": False}
        output.put("RECEIPT.json", encode(receipt))
        print(encode(receipt).decode(), end="", flush=True)
        return 0
    except Exception as exc:
        clock.close()
        failures = []
        if output is not None:
            candidates = []
            if hasattr(exc, "prefix"):
                try:
                    need(args.mode == "producer" and arithmetic_encode is not None,
                         "producer-only exact Fraction failure wire")
                    raw_prefix = arithmetic_encode(exc.prefix)
                    need(type(raw_prefix) is bytes and len(raw_prefix) <= (8 << 20),
                         "complete arithmetic failure prefix cap")
                    candidates.append(("FAILURE_ARITHMETIC_PREFIX.json", raw_prefix))
                except Exception as failure:
                    failures.append("arithmetic_prefix: " + type(failure).__name__ + ": " + str(failure))
            pending = getattr(exc, "pending_bytes", None)
            if type(pending) is bytes:
                try:
                    need(len(pending) <= MATH_FILE, "complete pending original cap")
                    candidates.append(("PENDING.original.bin", pending))
                    candidates.append(("PENDING_IDENTITY.json", encode({
                        "name": getattr(exc, "pending_name", None), "pin": pin(pending)})))
                except Exception as failure:
                    failures.append("pending_original: " + type(failure).__name__ + ": " + str(failure))
            try:
                full_trace = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)).encode()
                need(len(full_trace) <= (1 << 20), "full failure traceback cap")
                candidates.append(("FAILURE_TRACEBACK.txt", full_trace))
            except Exception as failure:
                failures.append("traceback: " + type(failure).__name__ + ": " + str(failure))
            error = {"status": "FAILED", "mode": args.mode, "error_type": type(exc).__name__,
                     "message": str(exc)[:1000], "phase": clock.phase, "alarm": clock.alarm,
                     "elapsed_ns": time.monotonic_ns() - clock.started,
                     "reserved_bytes": output.reserved[0],
                     "reserved_names": sorted(output.reserved[1]), "complete": output.complete,
                     "math_reservation": {"bytes": output.reserved[2], "files": output.reserved[3]},
                     "metadata_reservation": {"bytes": output.reserved[4], "files": output.reserved[5]},
                     "preservation_errors_before_writes": list(failures)}
            candidates.append(("FAILURE_PROCESS.json", encode(error)))
            for name, raw in candidates:
                try:
                    output.put(name, raw)
                except Exception as failure:
                    failures.append(type(failure).__name__ + ": " + str(failure))
        print(json.dumps({"passed": False, "error": type(exc).__name__,
                          "message": str(exc)[:1000], "preservation_errors": failures}), file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())



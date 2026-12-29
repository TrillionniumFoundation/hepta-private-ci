"""Compare the upstream thread observation code with equivalent directory reads."""
import json
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
from time import monotonic_ns, process_time_ns

import meter
from overlay import OLD


def wire(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def audit(root, previous):
    sys.path.insert(0, str(previous))
    from history import PREFIX, raw, check
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    original = raw(root, PREFIX + "sample_peer_profile.py").decode()
    original = original[original.index("def inspect("):original.index("def execute(")]
    check(original.count('Path("/proc")') == 1, "inspect source")
    stats = json.loads(raw(root, PREFIX + "reg96_clocks_a.json"))[1]["profiles"]
    check(stats["B"]["pids.current"] == "201", "fixture source")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        cgroup = folder / "cgroup"
        cgroup.mkdir()
        for key, value in stats["B"].items():
            if key.startswith("pids."):
                (cgroup / key).write_text(value + "\n")
        pids = list(range(101, 117))
        fake = folder / "proc"
        for pid in pids:
            (fake / str(pid) / "task").mkdir(parents=True)
        total = 0
        for kind, count in stats["B"].items():
            if not kind.startswith("pids."):
                for i in range(count):
                    pid = pids[total % 16]
                    entry = fake / str(pid) / "task" / str(total)
                    entry.mkdir()
                    (entry / "comm").write_text(kind + "-worker\n")
                    total += 1
        def trial(proc, ids, repeats):
            ctx = {"scope":lambda:cgroup, "wire":wire, "Path":Path, "fixture":proc}
            exec(original.replace('Path("/proc")', 'fixture'), ctx)
            peer = SimpleNamespace(root=folder)
            jobs = [SimpleNamespace(proc=SimpleNamespace(pid=p)) for p in ids]
            def read(v, stage):
                if v == "R":
                    ctx["inspect"](peer, jobs, stage)
                else:
                    sample = meter.count_tasks(ids, cgroup, proc)
                    with (peer.root / ("profile." + stage)).open("xb") as f:
                        f.write(wire(sample))
            def batch(arm):
                t0, c0 = monotonic_ns(), process_time_ns()
                for i in range(repeats):
                    read(arm, str(i))
                result = dict(arm=arm, cpu_ns=process_time_ns()-c0, elapsed_ns=monotonic_ns()-t0)
                for i in range(repeats):
                    p = folder / ("profile." + str(i))
                    check(p.read_bytes() == expected, "profile mismatch")
                    p.unlink()
                return result
            ctx["inspect"](peer, jobs, "expected")
            path = folder / "profile.expected"
            expected = path.read_bytes()
            if proc == fake:
                check(expected == wire(stats["B"]), "not the historical distribution")
            path.unlink()
            return [batch(v) for v in "RTTRTRRT"]
        live = trial(Path("/proc"), [os.getpid()], 3)
        static = trial(fake, pids, 3)
        return dict(instrument="count and write thread names only, excludes new CPU clocks",
                    repetitions=3, fixture_threads=total, no_qualification=True,
                    live_single_process=live, fixture_16_lanes=static)


if __name__ == "__main__":
    args = sys.argv[1:]
    print(json.dumps(audit(Path(args[0]), Path(args[1]) if len(args)>1 else OLD),
                     indent=2, sort_keys=True))

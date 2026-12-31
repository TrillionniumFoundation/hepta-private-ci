"""Time process-cold reader construction separately from steady inference."""
from pathlib import Path
import json
import resource
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
clock = time.perf_counter_ns


def one(backend):
    packet = sys.stdin.buffer.read()
    t = clock()
    if backend == "no_cc":
        from machines import reader
        api = reader(packet, projection="numpy")
    else:
        from fused import reader
        api = reader(packet, backend=backend)
    from fastkernel import ref, sha, check
    imported = clock()-t
    x = next(ref.panels())[2][:1024].copy()
    t = clock()
    with api as run:
        ready = clock()-t
        start = clock()
        out = run(x[:1])["score"]
        first = clock()-start
        start = clock()
        full = run(x)["score"]
        batch = clock()-start
        check(out.tobytes() == full[:1].tobytes())
        close = clock()
    elapsed = clock()-close
    return dict(modules=imported, prepare=ready, first_one=first, next_batch=batch,
                close=elapsed, score=sha(full.tobytes()), peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def main():
    from equivalent import physical, check, sha
    from timing import snapshot
    modes = ["no_cc", "scheduled", "translated"]
    records = {k: [] for k in modes}
    t = clock()
    packet = physical()
    init = clock()-t
    samples = set()
    start = snapshot()
    for j in range(3):
        for mode in modes[j:]+modes[:j]:
            t = clock()
            data = subprocess.check_output([sys.executable, "-IB", str(Path(__file__).resolve()), mode],
                                           input=packet)
            end = clock()-t
            row = json.loads(data)
            row["full_process"] = end
            records[mode].append(row)
            samples.add(row["score"])
    check(len(samples) == 1)
    summary = {}
    for k, rows in records.items():
        summary[k] = {m:statistics.median(r[m] for r in rows) for m in rows[0] if m not in ("score","peak_kib")}
    print(summary, flush=True)
    result = dict(physical_ns=init, before=start, after=snapshot(), ns=records, median_ns=summary)
    blob = (json.dumps(result, sort_keys=True, separators=(",", ":"))+"\n").encode()
    if sys.argv[1:] == ["--write"]:
        with (ROOT/"COLD.json").open("xb") as f:
            f.write(blob)
    print("COLD.json", len(blob), sha(blob))


if __name__ == "__main__":
    if sys.argv[1:] in ([], ["--write"]):
        main()
    else:
        print(json.dumps(one(sys.argv[1])))

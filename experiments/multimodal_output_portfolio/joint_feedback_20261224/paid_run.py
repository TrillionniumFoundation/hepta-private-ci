"""Physical delivery and fresh-interpreter recovery. No labels, scoring or ML import."""
from pathlib import Path
from hashlib import sha256
import json
import os
import subprocess
import sys
from time import monotonic

from paid_reader import request, Book, batch, identity, resume, require


def digest(p):
    return sha256(Path(p).read_bytes()).hexdigest()


def open_manifest(name):
    z = json.loads(Path(name).read_bytes())
    require(all(digest(k) == v for k, v in z["sources"].items()))
    return z


def measured(book, fd, n, eager):
    original = os.pread
    calls = total = 0
    def metered(handle, width, off):
        nonlocal calls, total
        b = original(handle, width, off)
        calls += 1
        total += len(b)
        return b
    try:
        os.pread = metered
        trace, record = batch(book, fd, n, eager)
        require(record["calls"] == calls and record["requested"] == total)
        return trace, record
    finally:
        os.pread = original


def check_cold(book, path, fd, data):
    # An independent test request only. No work here is counted as a user read.
    ref = request(book, fd, 0, 3)
    item = request(book, fd, 0, 3, checkpoint=True)
    if not isinstance(item, dict):
        require(item == ref and item[1] == 0)
        return None
    require(resume(book, fd, item) == ref)
    for change in (dict(book="mismatch"), dict(input=[]), dict(node=-1), dict(expiry=0)):
        try:
            resume(book, fd, {**item, **change})
            raise AssertionError("invalid checkpoint")
        except ValueError:
            pass
    ix, day = ref
    expected = (day, day-item["start"]+1, sha256(book.raw[ix]).hexdigest())
    return dict(saved=item, file=path.name, data=data.name), expected


def run(home):
    begin = monotonic()
    models = open_manifest("paid-export.json")["policies"]
    streams = open_manifest("paid-inputs.json")["groups"]
    binding = open_manifest("tree-exit-evaluation.json")["panels"]
    files = ["paid_reader.py", "paid_run.py", "paid-export.json", "paid-inputs.json", "tree-exit-evaluation.json"]
    sig = {k:digest(k) for k in files}
    reloads, wanted = [], []
    totals = {}
    require(sys.byteorder == "little")
    for j, (stage, info) in enumerate(sorted(streams.items())):
        path = home/(stage+".bin")
        require(digest(path) == info["sha"] and info["bytes"] == 4*info["n"])
        fd = os.open(path, os.O_RDONLY)
        try:
            ref = identity(fd)
            results = []
            for i, m in enumerate(models):
                row = {}
                for s, (arm, plan) in enumerate(sorted(m.items())):
                    script = home/f"policy-{i}-{arm}.bin"
                    book = Book(script, plan["sha"])
                    eager_first = (j+i+s)%2 == 1
                    logs = {}
                    pairs = {}
                    for eager in (eager_first, not eager_first):
                        pairs[eager], logs[eager] = measured(book, fd, info["n"], eager)
                    require(pairs[0] == pairs[1] and pairs[0].itemsize == 2)
                    require(logs[0]["delivered"] == logs[1]["delivered"] ==
                            binding[stage]["models"][i][arm]["delivered"])
                    require(ref == identity(fd))
                    row[arm] = dict(trace=sha256(pairs[0].tobytes()).hexdigest(), first_eager=eager_first,
                                    delivered=logs[0]["delivered"],
                                    lazy=[logs[0][k] for k in ("calls", "requested", "seconds")],
                                    eager=[logs[1][k] for k in ("calls", "requested", "seconds")])
                    if stage == "train":
                        restart = check_cold(book, script, fd, path)
                        if restart is not None:
                            a, b = restart
                            reloads.append(a)
                            wanted.append(b)
                results.append(row)
                print(stage, i, round(monotonic()-begin, 2), flush=True)
        finally:
            os.close(fd)
        require(digest(path) == info["sha"])
        totals[stage] = results
    saved = home/"recovery.json"
    saved.write_text(json.dumps(reloads))
    begin_cold = monotonic()
    p = subprocess.run([sys.executable, "-I", "-B", "paid_reader.py", str(home), str(saved)],
                       check=True, capture_output=True, text=True)
    expect = [f"{d} {n} {sha}" for d, n, sha in wanted]
    require(expect and p.stdout.splitlines() == expect and not p.stderr)
    cold = dict(checkpoints=len(wanted), reads=sum(n for _, n, _ in wanted),
                refused=len(wanted)*4, seconds=monotonic()-begin_cold)
    require(all(digest(k) == v for k, v in sig.items()))
    with Path("paid-execution.json").open("x") as f:
        json.dump(dict(seconds=monotonic()-begin, cold=cold, sources=sig, groups=totals),
                  f, sort_keys=True, separators=(",", ":"), allow_nan=False)
        f.write("\n")
    print(cold)


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(os.environ["PAID_HOME"]))

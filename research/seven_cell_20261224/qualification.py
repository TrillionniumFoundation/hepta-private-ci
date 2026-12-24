"""Live and fresh-process cold checks. Keep outputs in a new, private directory."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import time

from kernels import INPUTS


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def require(condition, description):
    if not condition:
        raise ValueError(description)


def manifest(root):
    return {str(f.relative_to(root)): sha256(f.read_bytes()).hexdigest()
            for f in sorted(root.rglob("*")) if f.is_file()}


def verify_calls(calls):
    schedule = ["quarter", "trace", "trace"] + ["memory"] * 5
    schedule += ["quarter", "trace", "trace"] + ["memory"] * 8 + ["trace"] * 2
    require([v["kernel"] for v in calls] == schedule, "wrong call order")
    ops = []
    for i, row in enumerate(calls, 1):
        kind = row["kernel"]
        size = {"quarter": 128, "trace": 832, "memory": 88}[kind]
        require(row["index"] == i and row["status"] == size, "wrong index/status")
        require(row["library"] == INPUTS[kind][-1], "object changed")
        before, after = [[bytes.fromhex(b) for b in row[which]] for which in ("before", "after")]
        lens = [68, 88, 68] if kind == "memory" else [size, size, 0]
        guards = [0xa7]*3 if kind == "memory" else [0xd3, 0xa5, 0xc7]
        for frames in (before, after):
            require([len(b)-32 for b in frames] == lens, "frame lengths")
            for frame, guard in zip(frames, guards, strict=True):
                require(frame[:16] == frame[-16:] == bytes([guard])*16, "guard")
        require(before[0] == after[0] and before[2] == after[2], "input changed")
        require(before[1][16:-16] == bytes([0x6d if kind == "memory" else 0xa5])*size, "sentinel")
        payload = before[0][16:-16]
        output = after[1][16:-16]
        if kind == "quarter":
            theta = int.from_bytes(payload[16:24], "little", signed=True)
            require(theta == (0 if i == 1 else 1 << 24), "wrong parent")
            require(int.from_bytes(output[24:32], "little", signed=True) == theta//4, "wrong write")
        if kind == "memory":
            ops.append(int.from_bytes(before[2][24:32], "little"))
        if kind == "trace":
            opcode = int.from_bytes(payload[192:200], "little")
            require(opcode == (1 if i in (2, 10) else 2 if i in (3, 11) else 3), "trace operation")
            if i in (20, 21):
                advance = calls[10 if i == 20 else 2]
                prior = bytes.fromhex(advance["after"][1])[16:-16]
                require(payload[256:] == prior[192:768], "wrong saved trace state")
                require(payload[96:128] == prior[96:128], "wrong context")
                credit = int.from_bytes(output[768:776], "little", signed=True)
                require(credit == (1 if i == 20 else -1)*(1 << 21), "wrong settlement")
    require(ops == [1, 4, 1, 3, 3, 4, 1] + [3]*6, "MEM sequence")
    return dict(Counter(schedule))


def run(exe, libs, path):
    replies = []
    durations = []
    require(not path.exists(), "run directory must be new")
    for phase in ("live", "cold"):
        args = [HERE/"bridge.py", libs] if phase == "live" else [path/"absent.py", path/"absent"]
        start = time.monotonic_ns()
        raw = subprocess.check_output([exe, phase, path, *args], timeout=75)
        durations.append(time.monotonic_ns() - start)
        replies.append(json.loads(raw))
        if phase == "live":
            files = manifest(path)
        else:
            require(manifest(path) == files, "cold changed persisted bytes")
    require(replies[0] == replies[1], "cold result changed")
    calls = []
    for begin in sorted((path/"calls").glob("*.begin")):
        first = json.loads(begin.read_bytes())
        returned = json.loads(begin.with_suffix(".return").read_bytes())
        require(all(first[k] == returned[k] for k in first), "BEGIN/RETURN differ")
        calls.append(returned)
    require(len(list((path/"calls").glob("*.return"))) == len(calls), "orphan return")
    counts = verify_calls(calls)
    return {"report": replies[0], "cold_matches": True, "calls": calls,
            "files": files, "duration_ns": durations, "kernel_counts": counts,
            "exe_sha256": sha256(exe.read_bytes()).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("exe", type=Path)
    parser.add_argument("libs", type=Path)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    data = run(args.exe.resolve(), args.libs.resolve(), args.run.resolve())
    with args.run.with_name(args.run.name+".json.gz").open("xb") as out:
        out.write(gzip.compress(json.dumps(data, sort_keys=True).encode(), mtime=0))
    print(json.dumps(data["report"], indent=2))

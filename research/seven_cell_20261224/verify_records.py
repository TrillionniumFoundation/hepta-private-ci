"""Recompute record digests and semantics offline, or repeat both live/cold pairs."""
import argparse
from collections import Counter
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import time

from kernels import INPUTS
from qualification import HERE, ROOT, manifest, require, verify_calls
from shadow import PIN

Q = 1 << 24
L = Q // 4


def sources():
    base = ROOT / "codex-rs/hepta-agentd/examples/mem_credit_native"
    inputs = [base.with_suffix(".rs"), *sorted(base.glob("*.rs"))]
    inputs.extend(HERE / (name + ".py") for name in ("bridge", "shadow", "kernels", "qualification"))
    return {str(p.relative_to(ROOT)): sha256(p.read_bytes()).hexdigest() for p in inputs}


def digest(row):
    return sha256(json.dumps(row, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def custody(files, name, returned, fields):
    start = {k: returned[k] for k in fields}
    require(digest(start) == files[name + ".begin"], "begin digest")
    require(digest(returned) == files[name + ".return"], "return digest")


def frames(row):
    kind = row["kernel"]
    size = {"quarter": 128, "trace": 832, "memory": 88}[kind]
    require(row["status"] == size and row["library"] == INPUTS[kind][-1], "ABI")
    a, b = [[bytes.fromhex(data) for data in row[side]] for side in ("before", "after")]
    lens = (68, 88, 68) if kind == "memory" else (size, size, 0)
    guards = (167, 167, 167) if kind == "memory" else (211, 165, 199)
    for items in (a, b):
        for raw, n, g in zip(items, lens, guards, strict=True):
            require(len(raw) == n + 32 and raw[:16] == raw[-16:] == bytes([g])*16, "canary")
    require(a[0] == b[0] and a[2] == b[2], "input")
    require(a[1][16:-16] == bytes([109 if kind == "memory" else 165])*size, "sentinel")
    return a[0][16:-16], a[2][16:-16], b[1][16:-16]


def signed(buf, pos, width=8):
    return int.from_bytes(buf[pos:pos+width], "little", signed=True)


def check_series(data):
    report, step, calls = data["report"], data["step"], data["calls"]
    write = ["quarter", "trace", "trace"] + ["memory"] * 5
    plan = write + ["memory", "memory", "trace"] * 64 + write + ["memory"] * 2
    require([item["kernel"] for item in calls] == plan, "series order")
    ops, settled = [], []
    advance = None
    for i, row in enumerate(calls, 1):
        inp, op, out = frames(row)
        expected = 0 if i <= 200 else Q // 64
        if row["kernel"] == "quarter":
            require(signed(inp, 16) == 4*expected and signed(out, 24) == expected, "write bias")
        elif row["kernel"] == "memory":
            code = signed(op, 8)
            ops.append(code)
            if code == 3:
                require(signed(out, 80, 4) == signed(out, 84, 4) == expected, "readback")
        else:
            code = signed(inp, 192)
            require(code == (1 if i in (2, 202) else 2 if i in (3, 203) else 3), "trace phases")
            if i == 3:
                advance = out
            if code == 3:
                require(inp[256:] == advance[192:768] and inp[96:128] == advance[96:128], "trace")
                require(signed(inp, 232) == -2*(Q//64) and signed(out, 768) == -Q//128, "credit")
                settled.append(signed(out, 768))
    require(ops == [1, 4, 1] + [3]*130 + [1, 4, 1] + [3]*4, "register operations")
    require(len(settled) == report["uses"] == 64 and report["target_sum_q24"] == Q, "labels")
    require(report["calls"] == 200 and report["shadow_calls"] == 10, "accounting")
    require(report["production_adoption"] is False, "scope")
    require(report["v1_bias_q24"] == -sum(settled) == Q//2, "sum")
    require(step["parent"] == report["signed_parent"] and step["library"] == PIN, "source")
    require(step["row"] == [L, 64, 64*L+Q, 0, 0, 2*L], "step operands")
    require(step["result"] - L == report["next_read_q24"] == Q//64, "step result")
    target = Q//64
    require((report["v1_bias_q24"]//4 - target)**2 == 49*target**2, "risk ratio")


def verify(data, series):
    require(data["source"] == sources(), "source has changed")
    require(data["cold_matches"] is True, "cold mismatch")
    rows, files = data["calls"], data["files"]
    require(len(files) == (632 if series else 59), "file count")
    for i, row in enumerate(rows, 1):
        require(row["index"] == i, "sequence")
        custody(files, f"calls/{i:02}", row, ("index", "kernel", "library", "before"))
    if series:
        custody(files, "step", data["step"], ("library", "parent", "row"))
        check_series(data)
    else:
        verify_calls(rows)
        report = data["report"]
        require(report["adoption"] is False and report["unresolved"] == 0, "dual scope")
        a, b = report["parents"]
        for key in ("origin", "parent", "candidate_digest", "consumption_key"):
            require(a[key] != b[key], "parents mixed")
        for row, theta in ((a, 0), (b, Q)):
            require(row["read"] == theta//4 and row["parent_bias"] == theta, "old bias")
            require(row["target"] == L-theta//4 and row["credit"] == (row["read"]-row["target"])//2,
                    "dual credit")
            require(row["candidate_bias"] == theta-row["credit"], "dual update")
    return {"frames": dict(Counter(row["kernel"] for row in rows)),
            "files": len(files), "extra_step": int(series),
            "native_frame_ns": sum(row["duration_ns"] for row in rows),
            "owner_transport_ns": data["report"]["transport_ns"]}


def replay(exe, libs, run, series):
    require(not run.exists(), "new run directory required")
    times, reports = [], []
    for i, phase in enumerate(("series", "reopen") if series else ("live", "cold")):
        start = time.monotonic_ns()
        args = [run/"absent.py", run/"absent"] if i else [HERE/"bridge.py", libs]
        raw = subprocess.check_output([exe, phase, run, *args], timeout=240)
        times.append(time.monotonic_ns()-start)
        reports.append(json.loads(raw))
        if i == 0:
            files = manifest(run)
        else:
            require(manifest(run) == files and reports[0] == reports[1], "cold changed data")
    rows = [json.loads(p.read_bytes()) for p in (run/"calls").glob("*.return")]
    data = {"report": reports[0], "files": files, "calls": sorted(rows, key=lambda row: row["index"]),
            "cold_matches": True, "source": sources(), "duration_ns": times,
            "exe_sha256": sha256(exe.read_bytes()).hexdigest()}
    if series:
        data["step"] = json.loads((run/"step.return").read_bytes())
    verify(data, series)
    with run.with_suffix(".json.gz").open("xb") as out:
        out.write(gzip.compress(json.dumps(data, sort_keys=True).encode(), mtime=0))
    return data


def negatives(data):
    # Also check semantics independently of the saved per-file hashes.
    bad = 0
    for i, pos in ((0, 0), (10, 16+768), (209, 16+80)):
        trial = deepcopy(data)
        out = trial["calls"][i]["after"]
        buf = bytearray.fromhex(out[1])
        buf[pos] ^= 1
        out[1] = buf.hex()
        try:
            check_series(trial)
        except ValueError:
            bad += 1
    for key in ("row", "result", "parent"):
        trial = deepcopy(data)
        trial["step"][key] = 0
        try:
            check_series(trial)
        except ValueError:
            bad += 1
    require(bad == 6, "negative control")
    return bad


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", nargs=3, type=Path, metavar=("EXE", "LIBS", "FRESH"))
    args = parser.parse_args()
    if args.live:
        exe, libs, dest = [p.resolve() for p in args.live]
        dest.mkdir(mode=0o700)
    for label, series in (("dual_parent", False), ("series", True)):
        if args.live:
            data = replay(exe, libs, dest / label, series)
        else:
            with gzip.open(HERE/(label + ".json.gz")) as fh:
                data = json.load(fh)
        print(label, verify(data, series))
        if series:
            print("negative controls rejected", negatives(data))

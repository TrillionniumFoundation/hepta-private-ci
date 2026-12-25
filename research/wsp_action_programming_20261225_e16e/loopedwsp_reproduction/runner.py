#!/usr/bin/env python3
"""Pinned upstream weight replay; independent task oracles, no weight generation.

Print one JSON report. No downloads, installs, model API calls, or file writes.
The only imported third-party runtime is the SHA-verified upstream NumPy runner.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import platform
import resource
import subprocess
import sys
import time
from collections import deque
from pathlib import Path

sys.dont_write_bytecode = True
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                 "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"
resource.setrlimit(resource.RLIMIT_CPU, (60, 65))
import numpy as np

MAZES = {
    "maze_5": ["#####", "#S  #", "# #G#", "#   #", "#####"],
    "maze_9": ["#########", "#S  #   #", "# # # # #", "# #   # #",
               "# ### # #", "#     # #", "### ### #", "#      G#", "#########"],
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_digest(value):
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def verify_files(repo, pin):
    head = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"],
                                   text=True, timeout=10).strip()
    if head != pin["commit"]:
        raise ValueError("upstream commit mismatch")
    actual = {name: digest((repo / name).read_bytes()) for name in pin["files_sha256"]}
    if actual != pin["files_sha256"]:
        raise ValueError("upstream source/config/weight/license SHA mismatch")
    return actual


def maze_oracle(rows):
    """BFS from S with predecessor links; never calls the author's checker."""
    n, text = len(rows), "".join(rows)
    assert all(len(row) == n for row in rows)
    start, goal = text.index("S"), text.index("G")
    parent, pending = {start: None}, deque([start])
    while pending:
        current = pending.popleft()
        if current == goal:
            break
        r, c = divmod(current, n)
        for dr, dc in ((1, 0), (0, -1), (0, 1), (-1, 0)):
            rr, cc = r + dr, c + dc
            nxt = rr * n + cc
            if 0 <= rr < n and 0 <= cc < n and text[nxt] != "#" and nxt not in parent:
                parent[nxt] = current
                pending.append(nxt)
    if goal not in parent:
        raise ValueError("fixture must be solvable")
    path, cursor = [], goal
    while cursor is not None:
        path.append(cursor)
        cursor = parent[cursor]
    expected = list(text)
    for p in path[1:-1]:
        expected[p] = "o"
    return "".join(expected), len(path) - 1


def hanoi_plan(disks, source=0, target=2):
    if disks == 0:
        return []
    other = 3 - source - target
    return (hanoi_plan(disks - 1, source, other) + [[disks, source, target]]
            + hanoi_plan(disks - 1, other, target))


def score(name, arg, ids, io):
    if name == "maze":
        expected, distance = maze_oracle(arg)
        actual = "".join(io["charset"][i] for i in ids)
        return {"correct": actual == expected, "shortest_edges": distance,
                "oracle_sha256": digest(expected.encode()), "decoded": actual}
    n, positions, moves, legal = int(arg), [0] * (int(arg) + 1), [], True
    first_error = None
    for step, token in enumerate(ids):
        try:
            move = json.loads(io["vocab"][token])
            d, source, target = move
            ok = (all(type(x) is int for x in move) and 1 <= d <= n
                  and 0 <= source < 3 and 0 <= target < 3 and source != target
                  and positions[d] == source
                  and all(positions[k] not in (source, target) for k in range(1, d)))
            if not ok:
                raise ValueError("illegal move")
            positions[d] = target
            moves.append(move)
        except (ValueError, TypeError, IndexError):
            legal, first_error = False, step
            break
    expected = hanoi_plan(n)
    goal = legal and positions[1:] == [2] * n
    return {"correct": goal and moves == expected, "legal": legal, "goal": goal,
            "first_invalid_step": first_error, "moves": len(ids),
            "optimal_moves": (1 << n) - 1, "oracle_sha256": json_digest(expected)}


def weight_arrays(net):
    out = {f"embedding_{i}": v for i, v in enumerate(net["emb"])}
    for prefix, group in [("readout", net)] + [(f"layer_{i}", x) for i, x in enumerate(net["layers"])]:
        for name, value in group.items():
            if isinstance(value, np.ndarray):
                out[prefix + "." + name] = value
            elif hasattr(value, "vals"):
                out[prefix + "." + name] = value.vals
    return out


def weight_digest(arrays):
    h = hashlib.sha256()
    for name, a in sorted(arrays.items()):
        h.update(name.encode())
        h.update(str(a.shape).encode())
        h.update(a.dtype.str.encode())
        h.update(a.tobytes())
    return h.hexdigest()


def run(repo, pin):
    started = time.monotonic()
    verified = verify_files(repo, pin)
    spec = importlib.util.spec_from_file_location("pinned_loopedwsp", repo / "weights/run.py")
    upstream = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(upstream)
    rows, models, checks = [], {}, []
    for name, cases, coordinate in (
        ("maze", list(MAZES.items()), (14, 4)),
        ("hanoi", [("hanoi_3", 3), ("hanoi_5", 5)], (144, 1)),
    ):
        net = upstream.load(name)
        arrays = weight_arrays(net)
        snapshot = {k: a.copy() for k, a in arrays.items()}
        original_digest = weight_digest(arrays)
        w = net["W_out"]
        cols = np.repeat(w.cols, np.diff(np.r_[w.starts, len(w.vals)]))
        matches = np.flatnonzero((w.rows == coordinate[0]) & (cols == coordinate[1]))
        assert len(matches) == 1, "control coordinate absent in the published weight file"
        slot, original = int(matches[0]), float(w.vals[matches[0]])
        assert original != 0
        with np.load(repo / f"weights/networks/{name}.npz", allow_pickle=False) as z:
            keys = [k[:-6] for k in z.files if k.endswith(".shape")]
            models[name] = {"dense_parameters": sum(int(np.prod(z[k + ".shape"])) for k in keys),
                            "stored_nonzero": sum(len(z[k + ".val"]) for k in keys),
                            "control_tensor": "out.W", "control_coordinate": list(coordinate),
                            "original": original, "perturbed": -original,
                            "original_parameter_digest": original_digest}
        baseline = {}
        for phase in ("baseline", "no_op", "local_perturbation", "restored"):
            w.vals[slot] = -original if phase == "local_perturbation" else original
            changed = sum(int(np.count_nonzero(a != snapshot[k])) for k, a in arrays.items())
            expected_changes = int(phase == "local_perturbation")
            checks.append(changed == expected_changes)
            current_digest = weight_digest(arrays)
            checks.append((current_digest == original_digest) == (changed == 0))
            for case, arg in cases:
                # A finite decoding guard, identical in every control, does not edit weights.
                if name == "hanoi":
                    net["cfg"]["max_new"] = (1 << arg) + 2
                text = "\n".join(arg) if name == "maze" else str(arg)
                tokens = upstream.prompt(name, net["cfg"]["io"], text)
                cpu0 = time.process_time()
                ids = upstream.generate(net, tokens)
                elapsed = time.process_time() - cpu0
                verdict = score(name, arg, ids, net["cfg"]["io"])
                if phase == "baseline":
                    baseline[case] = ids
                same = ids == baseline[case]
                expected_pass = phase != "local_perturbation"
                checks.append(verdict["correct"] == expected_pass)
                checks.append(same == expected_pass)
                rows.append({"case": case, "phase": phase, "changed_weight_scalars": changed,
                             "parameter_digest": current_digest, "output_ids": ids,
                             "output_sha256": json_digest(ids), "same_as_baseline": same,
                             "cpu_seconds": round(elapsed, 6), "oracle": verdict})
        checks.append(weight_digest(arrays) == original_digest)
    checks.append(verify_files(repo, pin) == verified)
    stable_rows = [{k: v for k, v in row.items() if k != "cpu_seconds"} for row in rows]
    usage = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    report = {"status": "PASS" if all(checks) else "FAIL", "commit": pin["commit"],
              "upstream_files_sha256": verified, "models": models, "fixtures": MAZES,
              "cases": rows, "assertions_passed": sum(checks), "assertions_total": len(checks),
              "deterministic_result_sha256": json_digest(stable_rows),
              "python": platform.python_version(), "numpy": np.__version__,
              "platform": platform.platform(), "precision": "float64", "threads": 1,
              "cpu_seconds_self_and_children": round(usage.ru_utime + usage.ru_stime
                                                       + children.ru_utime + children.ru_stime, 6),
              "wall_seconds": round(time.monotonic() - started, 6),
              "max_rss_kib_linux": usage.ru_maxrss, "cpu_soft_hard_limit_seconds": [60, 65],
              "scope": "Four fixed inputs; pinned author inference; independent task oracles; not full benchmark",
              "mutation_scope": "one existing readout scalar per model, in memory only; source files untouched",
              "hanoi_decode_guard": "max_new=2**n+2 in all phases; no checkpoint modification"}
    print(json.dumps(report, separators=(",", ":"), ensure_ascii=False))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=Path("/tmp/wsp-e16e-loopedwsp/upstream"))
    args = parser.parse_args()
    pins = json.loads(Path(__file__).with_name("pin.json").read_text())
    raise SystemExit(run(args.upstream.resolve(), pins))

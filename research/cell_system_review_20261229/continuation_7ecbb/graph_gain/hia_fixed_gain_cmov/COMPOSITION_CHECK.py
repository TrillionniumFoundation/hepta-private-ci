"""Read-only independent integer audit of retained graph trace call domains."""
import gzip
import hashlib
import json
from pathlib import Path
import random
import sys
import zipfile

root, out = map(Path, sys.argv[1:])
cloud = root / "research/cell_system_review_20261229/continuation_7ecbb/cloud_graph"
summary = json.loads((cloud / "RESULT.json").read_bytes())
freeze = json.loads((cloud / "SOURCE_FREEZE.json").read_bytes())["files"]
for name, expected in freeze.items():
    data = (root / "tools/hcsn/cell_graph_20261229" / name).read_bytes()
    assert len(data) == expected["bytes"]
    assert hashlib.sha256(data).hexdigest() == expected["sha256"]
archive_sha = hashlib.sha256((cloud / "graph_result.zip").read_bytes()).hexdigest()
assert archive_sha == "8f9ce84c8a815fbed943225ddab1471c6e615686b2ae677d750896366f058654"
U, Q, H = (1 << 32) - 1, (1 << 29) - 1, (1 << 30) - 1
assert (6 * U + 7) // 8 + H == U
results, seen = [], set()
mode_counts, noise_counts = [0, 0], [0] * 9
mins = {k: U for k in ("x", "y", "output", "qx", "qy")}
maxs = {k: 0 for k in mins}
max_delta_num = max_disturbance_num = 0
with zipfile.ZipFile(cloud / "graph_result.zip") as z:
    assert json.loads(z.read("graph_result/RESULT.json")) == summary
    assert json.loads(z.read("graph_result/SOURCE_MANIFEST.json")) == freeze
    for row in summary["results"]:
        seed, delay, schedule = row["seed"], row["max_delay"], row["schedule"]
        assert (seed, delay, schedule) not in seen
        seen.add((seed, delay, schedule))
        packed = z.read("graph_result/" + row["trace"])
        assert hashlib.sha256(packed).hexdigest() == row["packed_sha256"]
        payload = gzip.decompress(packed)
        assert len(payload) == row["trace_bytes"]
        assert hashlib.sha256(payload).hexdigest() == row["trace_sha256"]
        trace = json.loads(payload)
        history = trace["initial_history"]
        assert history == [[(i + 1) * (1 << 24) + past * 97 for i in range(7)]
                           for past in range(delay + 1)]
        assert all(type(v) is int and 0 <= v <= U for h in history for v in h)
        rng = random.Random(20261229 + seed * 101 + delay * 1009
                            + (1 if schedule == "round_robin" else 0))
        sweeps, count = [], 0
        sweep = 1 if schedule == "synchronous" else 7
        assert len(trace["events"]) == 420
        for t, event in enumerate(trace["events"]):
            mode, active, delays, nxt = event
            assert type(mode) is int and mode in (0, 1) and mode == rng.randrange(2)
            assert active == (list(range(7)) if sweep == 1 else [(t + seed) % 7])
            assert delays == [[rng.randrange(delay + 1) for _ in range(7)] for _ in range(7)]
            assert len(nxt) == 7 and all(type(v) is int and 0 <= v <= U for v in nxt)
            a, b = 4 + mode, 2 - mode
            for i in range(7):
                if i not in active:
                    assert nxt[i] == history[-1][i]
                    continue
                j = (i + (1 if mode == 0 else -1)) % 7
                x, y = history[-1 - delays[i][i]][i], history[-1 - delays[i][j]][j]
                qx, rx = divmod(x, 8)
                qy, ry = divmod(y, 8)
                noise = rng.randrange(9)
                assert 0 <= x <= U and 0 <= y <= U and 0 <= noise <= H
                assert 0 <= qx <= Q and 0 <= qy <= Q and 0 <= rx <= 7 and 0 <= ry <= 7
                n = a * rx + b * ry
                carry = sum(n > threshold for threshold in (0, 8, 16, 24, 32, 40))
                via_witness = a * qx + b * qy + carry + noise
                direct = (a * x + b * y + 7) // 8 + noise
                assert via_witness == direct == nxt[i]
                delta_num = 8 * (direct - noise) - a * x - b * y
                assert 0 <= delta_num <= 7 and 8 * direct <= a * x + b * y + 72
                max_delta_num = max(max_delta_num, delta_num)
                max_disturbance_num = max(max_disturbance_num, 8 * noise + delta_num)
                for name, value in dict(x=x, y=y, qx=qx, qy=qy, output=direct).items():
                    mins[name], maxs[name] = min(mins[name], value), max(maxs[name], value)
                count += 1
                mode_counts[mode] += 1
                noise_counts[noise] += 1
            sweeps.append(set(active))
            if len(sweeps) >= sweep:
                assert set.union(*sweeps[-sweep:]) == set(range(7))
            history = (history + [nxt])[-delay - 1:]
        assert count == row["check"]["coordinate_updates"]
        results.append({"trace": row["trace"], "trace_sha256": row["trace_sha256"],
                        "packed_sha256": row["packed_sha256"], "transitions": 420,
                        "coordinate_calls_checked": count, "max_delay": delay,
                        "sliding_sweep": sweep, "all_call_domains_and_outputs_match": True})
expected = {(s, d, a) for s in (0, 1, 17, 97) for d in (0, 1, 3, 9)
            for a in ("synchronous", "round_robin")}
assert seen == expected and len(results) == summary["runs"] == 32
assert sum(r["coordinate_calls_checked"] for r in results) == summary["coordinate_updates"] == 53760
result = {"schema": "hepta.fixed-gain-frozen-trace-domain-audit.v1", "native_execution": False,
          "author_generator_or_checker_imported": False, "archive_sha256": archive_sha,
          "scanner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          "source_freeze": freeze, "runs": 32, "transitions": 13440,
          "coordinate_calls_checked": 53760, "mode_call_counts": mode_counts,
          "noise_counts_0_to_8": noise_counts, "minima": mins, "maxima": maxs,
          "max_rounding_residual": str(max_delta_num) + "/8",
          "max_noise_plus_rounding": str(max_disturbance_num) + "/8",
          "max_box_value": U, "max_box_noise": H, "closed_box_max_output": U,
          "all_source_and_trace_hashes_match": True, "all_calls_in_domain": True,
          "all_modes_delays_noise_recomputed_from_frozen_seed": True,
          "inactive_hold_and_sliding_fairness_checked": True, "results": results}
out.write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps({k: v for k, v in result.items() if k not in ("results", "source_freeze")}, indent=2))

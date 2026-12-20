"""Use the retained HIA native selector to control complete finite episodes."""

import argparse
from bisect import bisect_right
from datetime import datetime, timezone
import ctypes
import gzip
import hashlib
import json
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback


ROOT = Path(__file__).resolve().parent


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def bind_files(freeze, protocol):
    repo = Path(subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", "--show-toplevel"], text=True).strip())
    hashes = {}
    for name in protocol["source_files"] + list(protocol["inputs"]):
        path = (ROOT / name).resolve()
        relative, raw = path.relative_to(repo).as_posix(), path.read_bytes()
        if raw != subprocess.check_output(["git", "-C", str(repo), "show", freeze + ":" + relative]):
            raise ValueError("Published bytes differ: " + name)
        hashes[name] = digest(raw)
        if name in protocol["inputs"] and hashes[name] != protocol["inputs"][name]:
            raise ValueError("Input identity changed: " + name)
    return hashes


def native_paths(graph, policies, kernel, counts, draws, choose, horizon, counter, np):
    """One native decision per episode, then a scalar public-history interpreter."""
    support = [i for i, count in enumerate(counts) if count]
    if not 1 <= len(support) <= 2 or len(counts) > 3 or sum(counts) != 1 << 40:
        raise ValueError("Lottery exceeds the frozen HIA domain")
    first, second = support[0], support[-1]
    threshold = counts[first]
    terminal, components = [], []
    for words in draws.tolist():
        component = int(choose(words[0], threshold, first, second))
        counter["native_calls"] += 1
        if component not in support:
            raise ArithmeticError("Native selector rejected an admitted lottery")
        node, state, calls = 0, 0, [0, 0, 0, 0]
        for step in range(horizon):
            action = bisect_right(policies[component][node].tolist(), words[1 + 2 * step])
            if action == 0:
                break
            state = bisect_right(kernel[action - 1, state].tolist(), words[2 + 2 * step])
            calls[action - 1] += 1
            node = graph["lookup"][(tuple(calls), state)]
        terminal.append(node)
        components.append(component)
    return np.array(terminal, dtype=np.int64), np.array(components, dtype=np.int64)


def execute(protocol, output, started):
    import numpy as np

    previous = ROOT.parent / "portfolio_execution"
    sys.path.insert(0, str(previous))
    import verify_execution as reference

    image = (ROOT / protocol["native_image"]).resolve()
    if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
        raise RuntimeError("Retained ELF requires the declared Linux x86-64 runtime")
    library = ctypes.CDLL(str(image))
    choose = library.choose
    choose.argtypes = [ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint32, ctypes.c_uint32]
    choose.restype = ctypes.c_uint32
    output["native_library_loaded"] = True
    core, base, original = reference.core, reference.base, reference.original
    p = json.loads((previous / "EXECUTION_PROTOCOL.json").read_bytes())
    if (p["cdf_bits"], p["horizon"], p["episodes_per_lottery"]) != (40, 4, 8192):
        raise ValueError("Execution profile changed")
    learning = json.loads((reference.PRIOR / "LEARNING_PROTOCOL.json").read_bytes())
    env = base.environment(learning, 128, 202612142)
    if digest(env["context"].tobytes()) != p["context_sha256"]:
        raise ValueError("Frozen context identity changed")
    graph = original.graph(4)
    old = json.loads((reference.PRIOR / "CONSTRAINED_RESULTS.json").read_bytes())["attempts"][0]
    robust = json.loads((reference.PRIOR / "ROBUSTNESS_RESULTS.json").read_bytes())["attempts"][0]
    nominal = next(r for r in robust["reachability"] if r["delta"] == 0)
    calibrated = json.loads(gzip.decompress((reference.CALIB / "RESULTS.json.gz").read_bytes()),
                            object_hook=reference.decoded)["attempts"][0]
    if calibrated["status"] != "complete":
        raise ValueError("Original calibration is incomplete")
    output.update(contexts=[], selected_lotteries=0, refused_lotteries=0, native_calls=0,
                  matched_complete_episodes=0, observed_component_mismatches=0,
                  observed_terminal_mismatches=0, numpy=np.__version__)
    for c, record in enumerate(calibrated["contexts"]):
        if time.perf_counter() - started > protocol["limits"]["scientific_wall_seconds"]:
            raise TimeoutError("Frozen scientific wall budget exhausted")
        if record["context_index"] != c:
            raise ValueError("Context ordering changed")
        row = {"context_index": c, "selections": []}
        output["contexts"].append(row)
        policies = reference.policy_catalogue(c, record, old, nominal, graph, 4)
        kernel, kernel_counts = core.cdf_counts(env["kernel"][c], 40)
        if digest(kernel_counts.astype("<i8").tobytes()) != record["kernel_counts_sha256"]:
            raise ValueError("Kernel count identity changed")
        bounds = [next(look["bounds"] for look in candidate["looks"] if look["n"] == p["calibration_look"])
                  for candidate in record["candidates"]]
        for mode_index, mode in enumerate(p["profiles"]):
            selection = next(s for s in record["selections"] if s["n"] == p["calibration_look"] and s["mode"] == mode)
            item = {"mode": mode, "calibration_status": selection["status"]}
            row["selections"].append(item)
            if selection["status"] != "optimal":
                output["refused_lotteries"] += 1
                continue
            compiled = reference.compile_lottery(selection["weights"], bounds, mode)
            seed = [p["sample_seed"], c, mode_index]
            expected, expected_ids, draws = reference.sample_lottery(
                graph, policies, kernel, compiled["counts"], p["episodes_per_lottery"], seed)
            actual, actual_ids = native_paths(graph, policies, kernel, compiled["counts"],
                                              draws, choose, 4, output, np)
            component_errors = int(np.count_nonzero(actual_ids != expected_ids))
            terminal_errors = int(np.count_nonzero(actual != expected))
            output["observed_component_mismatches"] += component_errors
            output["observed_terminal_mismatches"] += terminal_errors
            histogram = np.bincount(actual, minlength=len(graph["nodes"]))
            item.update(seed_sequence=seed, root_counts=compiled["counts"], episodes=len(actual),
                        component_mismatches=component_errors, terminal_mismatches=terminal_errors,
                        root_component_counts=np.bincount(actual_ids, minlength=len(policies)).tolist(),
                        terminal_histogram=[[i, int(x)] for i, x in enumerate(histogram) if x],
                        draws_sha256=digest(draws.astype("<i8").tobytes()),
                        actual_component_sha256=digest(actual_ids.astype("<i8").tobytes()),
                        expected_component_sha256=digest(expected_ids.astype("<i8").tobytes()),
                        actual_terminal_sha256=digest(actual.astype("<i8").tobytes()),
                        expected_terminal_sha256=digest(expected.astype("<i8").tobytes()))
            if component_errors or terminal_errors:
                raise ArithmeticError("Retained HIA native execution disagreed with the frozen reference")
            output["selected_lotteries"] += 1
            output["matched_complete_episodes"] += len(actual)
    if len(output["contexts"]) != 128 or output["selected_lotteries"] + output["refused_lotteries"] != 256:
        raise ArithmeticError("Incomplete registered context/profile inventory")
    if output["native_calls"] != output["matched_complete_episodes"]:
        raise ArithmeticError("A complete episode lacked its native root decision")


def main():
    if not __debug__:
        raise RuntimeError("Run without -O to preserve frozen dependency assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-commit", required=True)
    args = parser.parse_args()
    if len(args.freeze_commit) != 40 or any(c not in "0123456789abcdef" for c in args.freeze_commit):
        raise ValueError("Complete published freeze commit required")
    protocol = json.loads((ROOT / "PROTOCOL.json").read_bytes())
    hashes = bind_files(args.freeze_commit, protocol)
    index = ROOT / "ATTEMPTS.json"
    attempts = json.loads(index.read_bytes())["attempts"] if index.exists() else []
    if any(a["status"] == "running" for a in attempts):
        raise ValueError("Recover the original running attempt first")
    attempt = {"number": len(attempts) + 1, "status": "running", "freeze_commit": args.freeze_commit,
               "source_input_sha256": hashes, "started_utc": datetime.now(timezone.utc).isoformat(),
               "runtime": {"python": platform.python_version(), "platform": platform.platform()},
               "training_updates": 0, "real_media_generation": False, "speedup_claimed": False}
    attempts.append(attempt)

    def save_index():
        temporary = index.with_suffix(".tmp")
        temporary.write_text(json.dumps({"schema": "hepta.ndu.native-portfolio.attempts.v1", "attempts": attempts}, indent=2) + "\n")
        temporary.replace(index)

    save_index()
    output, started, cpu = {"schema": "hepta.ndu.native-portfolio.result.v1"}, time.perf_counter(), time.process_time()
    try:
        execute(protocol, output, started)
        if hashes != {name: digest((ROOT / name).read_bytes()) for name in hashes}:
            raise ValueError("Bound source/input changed during execution")
        if time.perf_counter() - started > protocol["limits"]["scientific_wall_seconds"]:
            raise TimeoutError("Scientific wall budget exhausted before acceptance")
        attempt["status"] = "complete"
    except Exception:
        attempt["status"], output["error"] = "failed", traceback.format_exc()
    attempt.update(wall_seconds=time.perf_counter() - started, cpu_seconds=time.process_time() - cpu,
                   peak_process_rss_raw=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   peak_process_rss_unit="bytes" if sys.platform == "darwin" else "KiB",
                   native_calls=output.get("native_calls", 0), matched_complete_episodes=output.get("matched_complete_episodes", 0))
    output["attempt"] = dict(attempt)
    raw = (json.dumps(output, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()
    packed = gzip.compress(raw, mtime=0)
    name = f"attempt_{attempt['number']:03d}.json.gz"
    with (ROOT / name).open("xb") as stream:
        stream.write(packed)
    attempt.update(artifact=name, artifact_bytes=len(packed), artifact_sha256=digest(packed),
                   raw_bytes=len(raw), raw_sha256=digest(raw))
    save_index()
    print(json.dumps(attempt))
    if attempt["status"] != "complete":
        raise SystemExit(1)


if __name__ == "__main__":
    main()

"""Fixed posthoc policy mechanism validation; no physical sampling or training."""
import argparse
from fractions import Fraction
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import resource
import struct
import sys
import time
import traceback

START = time.monotonic()
ACTOR = "control/global_ndu_20261216/budgeted_action_reference/budgeted_four_neuron.py"
BRIDGE = "control/renewal/initial_gap_20261217/torch_initial_gap.py"
KERNEL = "control/renewal/initial_gap_20261217/initial_gap_kernel.py"
ANCHORS = {
    ACTOR: "39a098712a83959c9484a92588299a60b7d1aa37",
    BRIDGE: "9934243e291e1d5f78091b75c786f09694052bb7",
    KERNEL: "607ec103d97a4abb6fa4805a658b5abbfb5fc996",
    "policy90_reference.py": "d68ea88b6caf37488719c7a23b58ca2c3dc946ad",
    "old_policy500.json": "e0c7e6ba4d206f49d80087a2fd2826401fa26883",
    "tt_input_index.json": "ab63af13eaac67db88c3b530bc5dab12de389ade",
    "environment_receipt.json": "110a2c8d5b7336fb2930ce6204e71fada9b3f927",
}
REPRESENTATIVES = ("487501/2000000", "117/160", "39/32", "273/160",
                   "39/16", "39/10", "507/80", "57/5", "22")
REPAIRS = {(0, 0): 0, (0, 1): 3, (10, 0): 3, (10, 2): 0}
THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
           "NUMEXPR_NUM_THREADS", "NUMEXPR_MAX_THREADS", "VECLIB_MAXIMUM_THREADS",
           "BLIS_NUM_THREADS")
ATOL = 1e-12
MAX_TRACE = 3 * 2 ** 19
MAX_REPORT = 2 ** 18
MAX_OUTPUT = 2 ** 21


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def compact(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode()


def read_checked(root, table):
    need(root.is_absolute() and root.resolve() == root and root.is_dir(), "canonical input root")
    paths = tuple(root.rglob("*"))
    need(not any(p.is_symlink() for p in paths), "no source/input symlinks")
    need({str(p.relative_to(root)) for p in paths if p.is_file()} == set(table), "exact file namespace")
    result = {}
    for name, expected in table.items():
        path = root / name
        need(not Path(name).is_absolute() and path.is_relative_to(root)
             and ".." not in Path(name).parts, "relative input path")
        need(path.stat().st_size == expected["bytes"] <= 2 ** 20, "individual input size")
        raw = path.read_bytes()
        need(identity(raw) == expected, "input identity: " + name)
        result[name] = raw
    return result


def words(tensor):
    return [struct.pack(">d", float(v)).hex() for v in tensor.detach().reshape(-1)]


def output_words(result):
    features, logits, legal, logs, probabilities = result
    return [words(features), words(logits), list(legal), words(logs), words(probabilities)]


def checkpoint(deadline):
    usage = resource.getrusage(resource.RUSAGE_SELF)
    need(time.monotonic() <= deadline, "child duration deadline")
    need(usage.ru_maxrss * 1024 <= 2 ** 30, "observed peak RSS exceeded 1 GiB")


def box_certificate(record, output, winner):
    probabilities = [Fraction.from_float(float(x)) for x in output[4]]
    mass = sum(probabilities, Fraction(0))
    need(mass > 0 and all(x > 0 for x in probabilities), "represented positive weights")
    probabilities = [x / mass for x in probabilities]
    boxes = [tuple(Fraction(v) for v in q) for q in record["q_intervals"]]
    need(all(Fraction(1, 3) <= lo <= hi <= 1 for lo, hi in boxes), "original Q domain")
    ratio = Fraction(20086, 1000)
    reference = [ratio / (ratio + 3) if j == winner else 1 / (ratio + 3) for j in range(4)]
    worst_reference = sum(reference[j] * boxes[j][1] for j in range(4))
    need(boxes[winner][1] < min(boxes[j][0] for j in range(4) if j != winner)
         and worst_reference < min(boxes[j][0] for j in range(4) if j != winner),
         "uniform singleton high-set for Rhi")
    coefficients = [p - q for p, q in zip(probabilities, reference)]
    upper = sum(c * boxes[j][int(c >= 0)] for j, c in enumerate(coefficients))
    record.update(represented_weight_sum=str(mass),
                  represented_probabilities=list(map(str, probabilities)),
                  optimistic_Rhi_probabilities=list(map(str, reference)),
                  box_regret_upper=str(upper), ce_regret_upper=str(Fraction(30, 7) * upper),
                  singleton_reference_upper=str(worst_reference))
    need(max(probabilities) <= ratio * min(probabilities), "represented odds exceed Rhi")
    need(all(probabilities[winner] > probabilities[j] for j in range(4) if j != winner),
         "wrong repair winner")
    need(0 <= upper < Fraction(19, 193200), "four-state box bound misses frozen threshold")


def evaluate(args, report):
    deadline = START + args.remaining_seconds
    checkpoint(deadline)
    need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 3), "fixed Linux/Python")
    need(sys.dont_write_bytecode and sys.flags.isolated, "require -I -B")
    need(len(os.sched_getaffinity(0)) == 1 and os.nice(0) == 15, "one CPU and nice 15")
    need(resource.getrlimit(resource.RLIMIT_CPU) == (30, 31), "CPU soft/hard 30/31")
    need(resource.getrlimit(resource.RLIMIT_CORE) == (0, 0), "core dumps disabled")
    need(all(os.environ.get(name) == "1" for name in THREADS), "thread environment before import")
    need(args.manifest.is_file() and not args.manifest.is_symlink()
         and args.manifest.stat().st_size <= 65536, "bounded manifest file")
    raw_manifest = args.manifest.read_bytes()
    need(len(raw_manifest) <= 65536 and hashlib.sha256(raw_manifest).hexdigest() == args.manifest_sha256,
         "externally pinned manifest")
    manifest = json.loads(raw_manifest)
    before = read_checked(args.source_root, manifest["sources"])
    for name, blob in ANCHORS.items():
        need(manifest["sources"][name]["git_blob"] == blob, "fixed source anchor")
    need(Path(__file__).resolve() == args.source_root / "verify_policy90.py", "executing source path")
    index = json.loads(before["tt_input_index.json"])
    need(manifest["inputs"] == index["files"] and len(index["files"]) == 20, "original twenty inputs")
    inputs = read_checked(args.input_root, manifest["inputs"])
    need(not any(k == p or k.startswith(p + ".") for k in sys.modules
                 for p in ("global_ndu_20261216", "renewal", "policy90_reference")), "fresh module namespace")
    sys.path[:0] = [str(args.source_root), str(args.source_root / "control")]
    import numpy as np
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    need(torch.__version__ == "2.14.1+cpu" and np.__version__ == "2.4.6", "fixed CPU packages")
    need(not torch.is_autocast_enabled("cpu"), "CPU autocast disabled")
    actor = importlib.import_module("global_ndu_20261216.budgeted_action_reference.budgeted_four_neuron")
    policy = importlib.import_module("policy90_reference")
    bridge = actor.gap_bridge
    for module, name in ((actor, ACTOR), (bridge, BRIDGE), (policy, "policy90_reference.py")):
        need(Path(module.__file__).resolve() == args.source_root / name, "actual imported file")
    need(bridge._blob == ANCHORS[KERNEL], "original bridge admits full original kernel")
    checkpoint(deadline)
    report["runtime"] = {"python": sys.version, "torch": torch.__version__, "numpy": np.__version__,
                         "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads(),
                         "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0),
                         "rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                         "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
                         "RSS_is_observed_not_AS_or_cgroup_limit": True}
    specification = json.loads(before["old_policy500.json"])
    phi85 = torch.tensor(specification["policy_flat_row_major"], dtype=torch.float64)
    need(phi85.shape == (85,) and int(torch.count_nonzero(phi85)) == 33, "original nonzero lambda500")
    theta = torch.zeros(147, dtype=torch.float64)
    theta[0], theta[3] = 1.0, 1.0
    theta[127:143].reshape(4, 4)[:, 3] = 4.0
    theta[143:147] = -2.0
    theta[42:127] = phi85
    phi90, repair = policy.extend85(phi85), policy.lambda40_policy()
    need(torch.equal(phi90[:80], phi85[:80]) and torch.equal(phi90[85:], phi85[80:])
         and not bool(phi90[80:85].any()), "zero extension layout")
    profile = actor.BudgetProfile(gamma=1.0)
    report.update(theta147_words=words(theta), zero_extension90_words=words(phi90),
                  repair90_words=words(repair), prompt_states=[], four_state_certificates=[],
                  max_absolute_differences=[0.0] * 4, torch_equal_counts=[0] * 4,
                  bit_equal_counts=[0] * 4, completed_states=0)
    grid = ("-7/8", "-3/8", "3/8", "7/8")
    with torch.no_grad(), (args.output / "states.jsonl").open("xb") as trace:
        for ip in range(16):
            data = json.loads(inputs["prompt_%02d.json" % ip])
            need(data["index"] == ip and data["prompt"] == [grid[ip // 4], grid[ip % 4]]
                 and data["legal_mask"] == "23" and len(data["state_records"]) == 72
                 and data["state_before_policy"] == {"decoder_reserve": 2, "free_remaining": 4,
                     "other_counts": [0, 0, 0], "step": 2, "total_remaining": 6},
                 "fixed original prompt/state family")
            prompt = torch.tensor([float(Fraction(x)) for x in data["prompt"]], dtype=torch.float64)
            report["encoder_calls"] += 1
            encoded, barriers, initial = actor._encode_once(theta, prompt)
            report["prompt_states"].append([ip, words(encoded), words(torch.stack(barriers)),
                                            words(torch.stack(initial))])
            for ib, rational_g in enumerate(REPRESENTATIVES):
                g = float(Fraction(rational_g))
                lo, hi = map(Fraction, data["gap_bins"][ib])
                need(lo < Fraction.from_float(g) < hi, "fixed representative strictly inside original bin")
                gaps = [theta.new_tensor(g), *initial[1:]]
                for n in range(8):
                    checkpoint(deadline)
                    state = data["state_records"][8 * ib + n]
                    need(state[:2] == [ib, n], "original state order")
                    counts = [n, 0, 0, 0]
                    report["pending_pair"] = {"state": [ip, ib, n], "gword": struct.pack(">d", g).hex()}
                    report["old_policy_calls"] += 1
                    old = actor._policy(theta, encoded, barriers, gaps, counts, 3, 2, profile)
                    report["pending_pair"]["old"] = output_words(old)
                    report["new_policy_calls"] += 1
                    new = policy.policy90(phi90, encoded, barriers, gaps, counts, 3, 2, profile)
                    report["pending_pair"]["new"] = output_words(new)
                    pairs = ((old[0], new[0][:16]), (old[1], new[1]), (old[3], new[3]), (old[4], new[4]))
                    differences = [float(torch.max(torch.abs(a - b))) for a, b in pairs]
                    equal = [bool(torch.equal(a, b)) for a, b in pairs]
                    bit_equal = [words(a) == words(b) for a, b in pairs]
                    row = compact([ip, ib, n, struct.pack(">d", g).hex(),
                                   report["pending_pair"]["old"], report["pending_pair"]["new"],
                                   equal, bit_equal, differences])
                    need(trace.tell() + len(row) <= MAX_TRACE, "trace byte cap")
                    trace.write(row)
                    trace.flush()
                    del report["pending_pair"]
                    need(old[2] == new[2] == (0, 1, 2, 4), "original legal mask")
                    need(equal[0] and all(math.isfinite(d) and d <= ATOL for d in differences),
                         "zero extension exceeds frozen absolute tolerance")
                    need(bool(new[0][16] == encoded[0] * old[0][10]), "only declared chi feature")
                    for j in range(4):
                        report["max_absolute_differences"][j] = max(report["max_absolute_differences"][j], differences[j])
                        report["torch_equal_counts"][j] += int(equal[j])
                        report["bit_equal_counts"][j] += int(bit_equal[j])
                    report["completed_states"] += 1
                    if ib == 0 and (ip, n) in REPAIRS:
                        report["new_policy_calls"] += 1
                        new40 = policy.policy90(repair, encoded, barriers, gaps, counts, 3, 2, profile)
                        certificate = {"state": [ip, ib, n], "winner_legal_index": REPAIRS[ip, n],
                                       "outputs": output_words(new40),
                                       "q_intervals": [data["q_catalog"][j]["interval"] for j in state[2]]}
                        report["four_state_certificates"].append(certificate)
                        box_certificate(certificate, new40, REPAIRS[ip, n])
    need(report["encoder_calls"] == 16 and report["old_policy_calls"] == 1152
         and report["new_policy_calls"] == 1156 and len(report["four_state_certificates"]) == 4,
         "fixed work count")
    checkpoint(deadline)
    need(read_checked(args.source_root, manifest["sources"]) == before, "source-after identity")
    need(read_checked(args.input_root, manifest["inputs"]) == inputs, "input-after identity")
    report.update(source_before_and_after=manifest["sources"], input_before_and_after=manifest["inputs"],
                  zero_extension_tolerance=ATOL, fresh_quality_evaluation=False, training=False,
                  physical_sampler_calls=0, new_Q_evaluations=0, CDF_calls=0, LP_calls=0, RNG_calls=0)
    checkpoint(deadline)


def main():
    parser = argparse.ArgumentParser()
    for name in ("source-root", "input-root", "output", "manifest"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--remaining-seconds", required=True, type=float)
    args = parser.parse_args()
    need(math.isfinite(args.remaining_seconds) and 0 < args.remaining_seconds <= 120, "bounded remaining duration")
    need(args.output.is_absolute() and args.output.resolve() == args.output, "canonical new output")
    need(args.output.parent.is_dir() and not args.output.exists(), "create-only output")
    args.output.mkdir()
    report = {"schema": "hepta.policy90.mechanism.v1", "complete": False, "accepted": False,
              "posterior_mechanism_check_only": True, "encoder_calls": 0,
              "old_policy_calls": 0, "new_policy_calls": 0, "completed_states": 0,
              "remaining_seconds": args.remaining_seconds, "parent_deadline_remains_authoritative": True}
    try:
        evaluate(args, report)
        report["complete"] = True
    except Exception as exc:
        report["error"] = {"type": type(exc).__name__, "message": str(exc)[:4096],
                           "traceback": traceback.format_exc(limit=8)[-8192:]}
    usage = resource.getrusage(resource.RUSAGE_SELF)
    report.update(elapsed_seconds_before_publication=time.monotonic() - START,
                  cpu_seconds=usage.ru_utime + usage.ru_stime, observed_peak_rss_bytes=usage.ru_maxrss * 1024)
    target = args.output / "verification.json"
    raw = compact(report)
    need(len(raw) <= MAX_REPORT, "report byte cap")
    target.write_bytes(raw)
    try:
        checkpoint(START + args.remaining_seconds)
        need(sum(p.stat().st_size for p in args.output.iterdir() if p.is_file()) <= MAX_OUTPUT, "total output cap")
    except Exception as exc:
        report["complete"] = False
        report["final_publication_error"] = str(exc)[:4096]
        raw = compact(report)
        need(len(raw) <= MAX_REPORT, "failure report byte cap")
        target.write_bytes(raw)
    print(json.dumps({"complete": report["complete"], "accepted": False,
                      "completed_states": report["completed_states"],
                      "verification": identity(raw)}, sort_keys=True), flush=True)
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

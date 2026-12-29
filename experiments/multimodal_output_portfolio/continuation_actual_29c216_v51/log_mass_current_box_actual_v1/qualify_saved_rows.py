"""Two independent exact series checks of three original saved log rows."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import os
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
def pin(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
def need(ok, label):
    if not ok:
        raise ValueError(label)
def enc(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode("ascii")
def q(value):
    return F(int(value[0]), int(value[1]))
def positive_series(x):
    need(type(x) is F and 0 <= x <= 32, "Independent exact domain")
    term = total = F(1)
    for k in range(1, 97):
        term = term * x / k
        total += term
        need(max(total.numerator.bit_length(), total.denominator.bit_length(),
                 term.numerator.bit_length(), term.denominator.bit_length()) <= 131072,
             "Independent finite integer bound")
    next_term = term * x / 97
    ratio = x / 98
    tail = next_term / (1 - ratio)
    return F(1) / (total + tail), F(1) / total

def main():
    t0, c0 = time.perf_counter(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
    resource.setrlimit(resource.RLIMIT_AS, (192 << 20, 192 << 20))
    signal.alarm(10)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    need(len(sys.argv) == 2, "Explicit source manifest SHA256")
    mraw = (ROOT / "SOURCE_MANIFEST.json").read_bytes()
    need(pin(mraw)["sha256"] == sys.argv[1], "Frozen manifest")
    manifest = json.loads(mraw)
    def sources():
        for name, wanted in manifest["files"].items():
            need(pin((ROOT / name).read_bytes()) == wanted, "Frozen source: " + name)
    sources()
    original = (ROOT / "inputs/BEFORE.original.json").read_bytes()
    need(pin(original) == {"bytes": 22143,
        "sha256": "2f71388b73f5705b2bd9c851a42c01499158b78288323803bcdb7940290c5ede"}, "Original BEFORE")
    before = json.loads(original)
    need(len(before["rows"]) == 2 and len(before["context_log_f64_le"]) == 2, "Complete original rows")
    spec = []
    for i, row in enumerate(before["rows"]):
        need(len(row["policy_log_f64_le"]) == 5, "All five original action words")
        spec.append(("action_" + str(i), row["row_id"], row["policy_log_f64_le"]))
    spec.append(("context", None, before["context_log_f64_le"]))
    sys.path.insert(0, str(ROOT / "source"))
    import log_mass
    rows, primary, independent = [], 0, 0
    for label, identity, words in spec:
        value = log_mass.row_mass(words, eta=F(4), maximum_zero_abs=F(1, 250))
        checks = []
        primary += len(words)
        for item in value["word_exponential_enclosures"]:
            lo, hi = positive_series(-q(item["log_value"]))
            need(q(item["lower"]) <= lo <= hi <= q(item["upper"]), "Whole independent enclosure inclusion")
            checks.append({"word": item["word"], "lower": log_mass.pair(lo), "upper": log_mass.pair(hi),
                           "terms": 96, "contained_in_primary_interval": True})
            independent += 1
        need(value["admitted"], "Original exact raw-zero bound <= 1/250")
        rows.append({"name": label, "row_id": identity, "mass": value, "independent": checks})
    need(primary == independent == 12, "All original twelve words")
    sources()
    result = {"schema": "ndu.root.saved-log-mass.actual.v1", "passed": True, "rows": rows,
        "primary_word_enclosures": primary, "independent_word_enclosures": independent,
        "raw_zero_rows": 3, "original_before": pin(original), "source_manifest": pin(mraw),
        "complete_source_before_after": True, "word_real_mass_only": True,
        "new_model_native_codec_J_evaluations": 0, "future_H2_rows_admitted": False,
        "IEEE_backup_monotonicity": False, "wall_seconds": time.perf_counter() - t0,
        "cpu_seconds": time.process_time() - c0,
        "resources": {"cpu_soft_hard": [4, 5], "address_space_bytes": 192 << 20,
                      "wall_alarm_seconds": 10, "affinity": sorted(os.sched_getaffinity(0))}}
    output = ROOT / "actual_v1"
    output.mkdir()
    body = enc(result)
    with (output / "RESULT.json").open("xb") as f:
        f.write(body); f.flush(); os.fsync(f.fileno())
    need((output / "RESULT.json").read_bytes() == body, "Full actual result readback")
    print(json.dumps({"passed": True, "result": pin(body), "primary_word_enclosures": primary,
        "independent_word_enclosures": independent, "cpu_seconds": result["cpu_seconds"],
        "wall_seconds": result["wall_seconds"], "new_model_native_codec_J_evaluations": 0}, sort_keys=True))

if __name__ == "__main__":
    main()

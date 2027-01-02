from fractions import Fraction as F
from pathlib import Path
import hashlib
import json

ROOT = Path("/home/agent/ndu-video-test-ndu34-282018-r399-v1")
result_raw = (ROOT / "actual_v1/RESULT.json").read_bytes()
result = json.loads(result_raw)
producer = json.loads((ROOT / "inputs/RESULT.original.json").read_bytes())
a = result["saved_calculation"]["arithmetic"]
checks = []
def require(value, label):
    if not value:
        raise AssertionError(label)
    checks.append(label)
def hexq(x):
    return F(int(x["numerator_hex"], 16), int(x["denominator_hex"], 16))
def decq(x):
    return F(int(x["numerator"]), int(x["denominator"]))
require(result["status"] == "PASS", "owner arithmetic completion")
require(result["first_error"] is None and result["secondary_errors"] == [], "retained errors empty")
require(result["sources_before"] == result["sources_used"] == result["sources_after"], "all12 source/input pins")
require(result["interpreter_before"] == result["interpreter_after"], "interpreter unchanged")
rows = producer["exact_delivered_gain"]["per_window"]
require(len(rows) == len(a["atoms"]) == 34, "original34 windows")
values = {}
for name, key in [("copy", "copy_mse"), ("delivered", "delivered_mse")]:
    ys = [-F(1, 4) - decq(r[key]) for r in rows]
    mu = sum(ys, F(0)) / 34
    second = sum((y*y for y in ys), F(0)) / 34
    variance = second - mu*mu
    v = a["values"][name]
    for label, exact in [("mean", mu), ("second_moment", second), ("variance", variance)]:
        require(hexq(v[label]) == exact, name + ":" + label)
    require(0 <= variance <= F(1, 4), name + ":variance range")
    lo, hi = hexq(v["root_lower"]), hexq(v["root_upper"])
    require(lo >= 0 and lo*lo <= 1+variance <= hi*hi, name + ":outward root squares")
    require(hi-lo <= F(1, 1 << 64), name + ":root width")
    lower, upper = mu-(hi-1)/4, mu-(lo-1)/4
    require(hexq(v["risk_lower"]) == lower and hexq(v["risk_upper"]) == upper,
            name + ":NDU interval")
    require(0 <= upper-lower <= F(1, 1 << 66), name + ":NDU width")
    values[name] = (lower, upper)
lo = values["delivered"][0] - values["copy"][1]
hi = values["delivered"][1] - values["copy"][0]
d = result["saved_calculation"]["difference"]
require(hexq(d["lower"]) == lo and hexq(d["upper"]) == hi, "exact difference")
require(hexq(d["width"]) == hi-lo <= F(1, 1 << 65), "exact difference width")
require(lo > 0 and d["classification"] == "POSITIVE", "strict positive empirical NDU gain")
require(a["isqrt_entered"] == a["isqrt_returned"] == 2, "two recorded roots")
record = {"schema": "hepta.saved-test-ndu.independent-moment-reader.v1",
          "passed": True, "checks": checks, "count": len(checks),
          "result": {"bytes": len(result_raw), "sha256": hashlib.sha256(result_raw).hexdigest()},
          "gain_lower": {"numerator": str(lo.numerator), "denominator": str(lo.denominator)},
          "gain_upper": {"numerator": str(hi.numerator), "denominator": str(hi.denominator)},
          "model_calls": 0, "optimizer_calls": 0, "candidate_imports": 0, "isqrt_calls": 0}
raw = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()
out = Path("/home/agent/ndu-r399-recovery/root-restored/TEST_NDU_INDEPENDENT_REVIEW.json")
with out.open("xb") as stream:
    stream.write(raw)
print(raw.decode(), end="")

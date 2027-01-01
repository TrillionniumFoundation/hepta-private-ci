"""Two closed-form joint optima, independent of the coordinate solver's trace."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import resource
import sys
import time

ROOT = Path(__file__).parent
BASE = ROOT.parent
FILES = {"group_output_mixture.py": ROOT / "group_output_mixture.py",
         "output_mixture_optimizer.py": BASE / "output_portfolio_optimizer_v1/output_mixture_optimizer.py",
         "saved_output_point.py": BASE / "proof/saved_reconstruction_extractor_v1/source/saved_output_point.py"}


def pins():
    return {name: dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
            for name, path in FILES.items() for raw in (path.read_bytes(),)}


def convert(value):
    if isinstance(value, F):
        return dict(numerator=str(value.numerator), denominator=str(value.denominator))
    raise TypeError(type(value).__name__)


def save(name, value):
    raw = json.dumps(value, default=convert, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
    with (ROOT / name).open("xb") as stream:
        stream.write(raw)
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)
before = pins()
save("QUALIFICATION_SOURCE_FREEZE.json", before)
sys.path[:0] = [str(ROOT), str(FILES["output_mixture_optimizer.py"].parent), str(FILES["saved_output_point.py"].parent)]
from group_output_mixture import maximize_group_mixture

report = dict(status="STARTED", sources_before=before, cases=[], model_calls=0)
started = time.monotonic_ns()
try:
    for name, old, new, curvature, optimum, limits in (
        ("distinct_interior_joint_peak", (F(-1, 2),) * 64 + (F(-5, 16),) * 64,
         (F(-1, 2),) * 64 + (F(-13, 16),) * 64, (F(1),) * 128,
         (F(1, 2), F(1, 4)), (F(1), F(1, 2))),
        ("one_group_fixed_zero_other_endpoint", (F(-3, 4),) * 64 + (F(-1, 2),) * 64,
         (F(-1, 2),) * 64 + (F(-3, 4),) * 64, (F(0),) * 128,
         (F(1), F(0)), (F(1), F(0)))):
        row = dict(name=name, journal={})
        report["cases"].append(row)
        answer = maximize_group_mixture(old, new, curvature, F.from_float(0.1), row["journal"])
        assert answer["weights"] == optimum and answer["limits"] == limits
        assert answer["gap_upper"] == 0 and answer["group_constraints_satisfied"]
        assert answer["lower"] <= F(-1, 4) if name == "distinct_interior_joint_peak" else True
        if name == "distinct_interior_joint_peak":
            assert answer["lower"] == answer["upper"] == F(-1, 4)
        else:
            assert answer["lower"] == answer["upper"] == F(-1, 2)
        row.update(status="PASS", answer=answer)
    report.update(sources_after=pins(), elapsed_ns=time.monotonic_ns() - started)
    assert report["sources_after"] == before
    report["status"] = "PASS"
except BaseException as error:
    report.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
finally:
    result_pin = save("QUALIFICATION_ACTUAL.json", report)
    print(json.dumps(dict(status=report["status"], cases=len(report["cases"]), result=result_pin)))
raise SystemExit(0 if report["status"] == "PASS" else 1)

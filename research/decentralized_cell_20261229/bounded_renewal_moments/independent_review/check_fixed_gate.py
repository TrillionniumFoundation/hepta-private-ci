"""Independent targeted post-review checks; not a replay of the 259-case suite."""
from pathlib import Path
import hashlib
import importlib.util
import json
import math
import sys
import warnings

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
INPUTS = HERE / "reviewed_final_inputs"
PINS = {
    "lift.py": "809b9c823a1bc15baf4eccd29a1b203392557ab512864f1714ec0495337c5a3a",
    "check_lift.py": "ee4204c9bb9fa325ceec71e1fd249efd2034127a86a0b39916f5648595d2840e",
    "THEORY_ZH.md": "dd68a47fe275cb28aaa300afad4932709c866ceaf29c4f162baff28fe3fbe876",
    "RESULTS.json": "8c49141940ec13f0340a53ea353d3ff7f244a132c2abf56fff943626369841ad",
    "upstream_moment_risk.py": "a03626e97176fd46bdc49c9015b261cbb04daf948514992f5e7b7fac9b74dbec",
}
for filename, digest in PINS.items():
    assert hashlib.sha256((INPUTS / filename).read_bytes()).hexdigest() == digest


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, INPUTS / filename)
    result = importlib.util.module_from_spec(spec)
    sys.modules[name] = result
    spec.loader.exec_module(result)
    return result


lift = module("reviewed_fixed_lift", "lift.py")
risk = module("reviewed_pinned_risk", "upstream_moment_risk.py")
checks = []


def check(name, condition, **detail):
    assert condition, (name, detail)
    checks.append(dict(name=name, passed=True, **detail))


old = (HERE / "original_inputs/lift.py").read_text()
new = (INPUTS / "lift.py").read_text()
check("generator-and-moment-prefix-unchanged",
      old.split("def bounded_utility", 1)[0] == new.split("def bounded_utility", 1)[0])
moments = lift.moment_lift([lift.Segment(1., .5)], .7)


def rejects(name, driver, fragment, reward=0.):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        try:
            lift.bounded_utility(moments, driver, risk.from_moments, reward)
        except ValueError as error:
            check(name, fragment in str(error), error_type=type(error).__name__, message=str(error))
        else:
            raise AssertionError(name + " was accepted")


rejects("original-product-overflow-rejected", risk.Driver(dt=1e308, rho=1e308, curvature=0), "coefficients")
rejects("rounded-zero-lower-slope-rejected", risk.Driver(dt=1., rho=1e20, curvature=1e20), "coefficients")
rejects("variance-over-dt-overflow-rejected", risk.Driver(dt=1e-320), "variance/dt")
rejects("midpoint-overflow-rejected", risk.Driver(dt=1e308, rho=0., curvature=0.), "midpoint", reward=1.)
rejects("independent-finite-bracket-endpoint-overflow-rejected",
        risk.Driver(dt=1., rho=1e15, curvature=1e15-1.), "bracket evaluation", reward=-1e307)


def nonfinite_solver(*args):
    output = risk.from_moments(*args)
    output["implicit_residual"] = math.nan
    return output


try:
    lift.bounded_utility(moments, risk.Driver(), nonfinite_solver)
except FloatingPointError as error:
    check("nonfinite-solver-output-rejected", "nonfinite" in str(error), message=str(error))
else:
    raise AssertionError("nonfinite solver output was accepted")

for name, driver in [
    ("ordinary-domain-accepted", risk.Driver()),
    ("large-finite-linear-domain-accepted", risk.Driver(dt=1., rho=1e100, curvature=0., beta=0.)),
]:
    output = lift.bounded_utility(moments, driver, risk.from_moments)
    check(name, math.isfinite(output["value"]) and math.isfinite(output["implicit_residual"])
          and not output["production_adoption"] and not output["numerical_enclosure_available"],
          value=output["value"], residual=output["implicit_residual"])

driver = risk.Driver(dt=.5, rho=.4, curvature=.4)
u_min, residual = risk.inverse_h(0., driver)
c_box = 1. / driver.h_prime(u_min)
check("fixed-reward-box-constant", u_min == 0. and residual == 0.
      and c_box == 5./6. and driver.inverse_lipschitz == 1.,
      u_min=u_min, c_box=c_box, global_constant=driver.inverse_lipschitz)

saved = json.loads((INPUTS / "RESULTS.json").read_text())
check("saved-259-run-identity-only-not-rerun",
      saved["passed"] == saved["checked"] == 259 and saved["all_checks_passed"]
      and all(item["passed"] for item in saved["checks"])
      and saved["source_sha256"] == {k: PINS[k] for k in ("lift.py", "check_lift.py")})
nonzero = [item for item in saved["checks"]
           if item["name"] == "capped-law-bound" and item["tail_bound"] > 0]
assert len(nonzero) >= 2
for i, item in enumerate((nonzero[0], nonzero[-1])):
    expected = item["utility"]["inverse_lipschitz"] * (
        item["tail_bound"] + item["utility"]["implicit_residual"]
        + item["capped_utility"]["implicit_residual"])
    actual = item["mathematical_tail_utility_bound"]
    check("saved-cap-bound-formula-" + str(i), math.isclose(expected, actual, rel_tol=1e-14, abs_tol=1e-300),
          expected=expected, actual=actual)

print(json.dumps(dict(schema="hepta.renewal.independent-postfix-review.v1", checked=len(checks),
                      passed=len(checks), checks=checks, source_sha256=PINS,
                      reran_original_259=False, production_adoption=False), ensure_ascii=False, sort_keys=True))

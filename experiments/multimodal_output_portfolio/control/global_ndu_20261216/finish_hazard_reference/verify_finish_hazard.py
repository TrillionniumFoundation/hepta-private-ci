"""Prospective deterministic gate; run only after source/protocol admission."""
import argparse
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback
import types
from decimal import Decimal, localcontext
from fractions import Fraction

PINS = {
    "finish_budget.py": "8822cce0c99507795834d2114ac0e7cf5dcc8067136a142ffbff543c489c1c1e",
    "finish_hazard.py": "5a132df90243c38fe03b7d64e4790de1fc7f21aa683ab62617de906bd8431740",
    "fixtures.json": "4e0da8566985a5cf69d5eedcc87ed458690215413cbe0813428ffe22bf0ba14a",
}
TRACE = {}


def close(a, b, atol, rtol=0):
    if not math.isfinite(a) or not math.isfinite(b) or abs(a-b) > atol+rtol*abs(b):
        raise AssertionError(f"mismatch {a!r} vs {b!r}; tol={atol}+{rtol}*abs(ref)")


def safe(value):
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": repr(value)}
    if isinstance(value, dict):
        return {str(k): safe(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [safe(v) for v in value]
    return value


def as_float(value):
    if isinstance(value, list):
        return [as_float(v) for v in value]
    return float(Fraction(value))


def tensor(value):
    return torch.tensor(as_float(value), dtype=torch.float64)


def load_sources(root):
    raw = {name: (root/name).read_bytes() for name in PINS}
    for name, data in raw.items():
        if hashlib.sha256(data).hexdigest() != PINS[name]:
            raise ValueError(f"source pin mismatch: {name}")
    package = types.ModuleType("_finish_gate")
    package.__path__ = [str(root)]
    sys.modules[package.__name__] = package
    modules = []
    for stem in ("finish_budget", "finish_hazard"):
        module = types.ModuleType("_finish_gate."+stem)
        module.__file__ = str(root/(stem+".py"))
        module.__package__ = "_finish_gate"
        sys.modules[module.__name__] = module
        exec(compile(raw[stem+".py"], module.__file__, "exec"), module.__dict__)
        modules.append(module)
    return (*modules, json.loads(raw["fixtures.json"]), raw)


def inputs(profile, fixture):
    topology = budget.build_topology(budget.Budget(**profile["budget"]))
    width, worlds = fixture["parameters"]["width"], fixture["parameters"]["worlds"]
    features = tensor(profile["observed_features"]).reshape(worlds, topology.decisions, width)
    quality = tensor(profile["terminal_quality"])
    theta = tensor(fixture["parameters"]["theta"])
    fees = budget.Fees(**fixture["parameters"]["fees"])
    return topology, features, quality, theta, fees


def scalar_oracle(theta, features, quality, topology, fees, eta):
    """Independent stdlib backward values and explicit complete-path scores."""
    width, K = len(theta)//2-1, topology.decisions
    costs = [float(v) for v in budget.fee_vector(topology, fees)]
    all_grad, all_lr, all_zero, all_values = [], [], [], []
    for x, q in zip(features, quality):
        utility = [(r if eta == 0 else -math.expm1(-eta*r)/eta)
                   for r in (value-cost for value, cost in zip(q, costs))]
        hazards, derivative = [], []
        for row in x:
            linear = [math.fsum(theta[a*width+j]*row[j] for j in range(width))
                      + theta[2*width+a] for a in range(2)]
            z = [1.5*math.tanh(v) for v in linear]
            h = 1/(1+math.exp(z[1]-z[0]))
            hazards.append(h)
            derivative.append([[1.5*(1-math.tanh(linear[a])**2)*value
                                for value in row+[1.0]] for a in range(2)])
        values = [0.0]*(K+1)
        values[K] = utility[K]
        for k in range(K-1, -1, -1):
            values[k] = hazards[k]*utility[k]+(1-hazards[k])*values[k+1]
        survival, gradient, masses = 1.0, [0.0]*len(theta), []
        def accumulate(target, k, first):
            for a, coefficient in enumerate((first, -first)):
                for j in range(width):
                    target[a*width+j] += coefficient*derivative[k][a][j]
                target[2*width+a] += coefficient*derivative[k][a][-1]
        for k, h in enumerate(hazards):
            accumulate(gradient, k, survival*h*(1-h)*(utility[k]-values[k+1]))
            masses.append(survival*h)
            survival *= 1-h
        masses.append(survival)
        lr, score_mean = [0.0]*len(theta), [0.0]*len(theta)
        for terminal, mass in enumerate(masses):
            score = [0.0]*len(theta)
            for k in range(terminal):
                accumulate(score, k, -hazards[k])
            if terminal < K:
                accumulate(score, terminal, 1-hazards[terminal])
            for j, value in enumerate(score):
                lr[j] += mass*utility[terminal]*value
                score_mean[j] += mass*value
        all_grad.append(gradient); all_lr.append(lr); all_zero.append(score_mean)
        all_values.append(values[0])
    n = len(all_values)
    average = lambda rows: [math.fsum(row[j] for row in rows)/n
                            for j in range(len(theta))]
    return math.fsum(all_values)/n, average(all_grad), average(all_lr), average(all_zero)


def run_groups(fixture, emit):
    params, tol = fixture["parameters"], fixture["tolerances"]
    atol, rtol = float(tol["full_gradient_atol"]), float(tol["full_gradient_rtol"])
    rows = []
    for profile in fixture["profiles"]:
        top, x, q, theta, fees = inputs(profile, fixture)
        b = top.budget
        K = min(b.grid_steps-1, (b.total-b.init-b.field-b.output)//(b.policy+b.field))
        assert K == top.decisions == profile["expected_decisions"]
        assert list(top.terminals[-1].forced_causes) == profile["expected_forced"]
        exact_prices = {name: Fraction(value) for name,value in vars(fees).items()}
        independently_expected_fees = []
        for k, row in enumerate(top.terminals):
            calls = k+int(k < K)
            spent = b.init+b.output+(k+1)*b.field+calls*b.policy
            assert row.planned_spent == spent <= b.total
            assert row.planned_remaining == b.total-spent
            assert row.planned_policy_calls == calls
            assert row.planned_field_queries == k+1 and row.planned_backbone_nfe == 2*(k+1)
            assert row.voluntary == (k < K)
            expected_fee = (exact_prices["init"]+exact_prices["output"]
                            +(k+1)*exact_prices["field"]+calls*exact_prices["policy"])
            assert budget.fee_vector(top,fees)[k] == expected_fee
            independently_expected_fees.append(str(expected_fee))
        rows.append({"profile": profile["name"], "decisions": K,
                     "terminals": [vars(r) for r in top.terminals],
                     "independent_fraction_fees": independently_expected_fees})
    emit("integer_budget_and_fees", rows)
    top, x, q, theta, fees = inputs(fixture["profiles"][0], fixture)
    logits, masses_fraction = [], []
    for row in fixture["rational_hazard_rows"]:
        hazards = [Fraction(v) for v in row]
        logits.append([[.5*math.log(float(h/(1-h))), -.5*math.log(float(h/(1-h)))]
                       for h in hazards])
        survival, masses = Fraction(1), []
        for h in hazards:
            masses.append(survival*h); survival *= 1-h
        masses_fraction.append(masses+[survival])
    z = torch.tensor(logits, dtype=torch.float64)
    mass = reference.stop_distribution(z, top)
    quality_rows = [q, torch.zeros_like(q), torch.ones_like(q)]
    checked = []
    with localcontext() as ctx:
        ctx.prec = 120
        dec = lambda r: Decimal(r.numerator)/Decimal(r.denominator)
        for quality in quality_rows:
            for risk in params["risk_profiles"]:
                eta = 0 if risk == "neutral" else 3
                result = reference.conditional_policy_value(z, quality, top, fees, risk)
                expected = []
                for m, mrow in enumerate(masses_fraction):
                    pieces = []
                    for k, probability in enumerate(mrow):
                        close(mass[m,k].item(), float(probability), float(tol["probability_abs"]))
                        r = Fraction.from_float(quality[m,k].item())-budget.fee_vector(top, fees)[k]
                        u = dec(r) if eta == 0 else (1-(-Decimal(eta)*dec(r)).exp())/Decimal(eta)
                        pieces.append(dec(probability)*u)
                    expected.append(sum(pieces))
                wanted = float(sum(expected)/Decimal(len(expected)))
                close(result["root_mean_utility"].item(), wanted, float(tol["utility_abs"]))
                checked.append({"risk": risk, "expected_decimal": str(sum(expected)/3),
                                "actual": result["root_mean_utility"].item()})
    emit("fraction_decimal_values", checked)
    gradients, fds, independence = [], [], []
    directions = [[float(i == j) for i in range(8)] for j in range(8)]
    for direction in fixture["gradient"]["dense_directions"]:
        d = as_float(direction); norm = math.sqrt(math.fsum(v*v for v in d))
        directions.append([v/norm for v in d])
    for profile in fixture["profiles"]:
        top, x, q, theta0, fees = inputs(profile, fixture)
        for risk in params["risk_profiles"]:
            theta = theta0.clone().requires_grad_(True)
            logits = reference.observed_logits(theta, x, top)
            result = reference.conditional_policy_value(logits, q, top, fees, risk)
            grad = torch.autograd.grad(result["root_mean_utility"], theta)[0].tolist()
            expected, analytic, lr, zero = scalar_oracle(theta0.tolist(), x.tolist(),
                q.tolist(), top, fees, 0 if risk == "neutral" else 3)
            TRACE.clear()
            TRACE.update(profile=profile["name"], risk=risk, grad=grad, analytic=analytic,
                         lr=lr, mean_path_score=zero, expected_value=expected,
                         actual_value=result["root_mean_utility"].item())
            close(result["root_mean_utility"].item(), expected, float(tol["utility_abs"]))
            for a, b, c, d in zip(grad, analytic, lr, zero):
                close(a,b,atol,rtol); close(c,b,atol,rtol); close(d,0,atol)
            gradients.append(dict(TRACE))
            for index, direction in enumerate(directions):
                d = torch.tensor(direction, dtype=torch.float64)
                wanted = math.fsum(a*b for a,b in zip(analytic,direction))
                for hstr in fixture["gradient"]["finite_difference_steps"]:
                    h = float(Fraction(hstr)); values = []
                    for sign in (-1,1):
                        z = reference.observed_logits(theta0+sign*h*d,x,top)
                        values.append(reference.conditional_policy_value(z,q,top,fees,risk)["root_mean_utility"].item())
                    fd = (values[1]-values[0])/(2*h)
                    TRACE["last_fd"] = {"direction":index,"h":hstr,"actual":fd,"expected":wanted}
                    close(fd,wanted,float(tol["finite_difference_atol"]),float(tol["finite_difference_rtol"]))
                    fds.append({"profile":profile["name"],"risk":risk,**TRACE["last_fd"]})
            xnc = x.transpose(1,2).contiguous().transpose(1,2)
            qnc = q.T.contiguous().T
            z2 = reference.observed_logits(theta0,xnc,top)
            r2 = reference.conditional_policy_value(z2,qnc,top,fees,risk)
            close(r2["root_mean_utility"].item(),result["root_mean_utility"].item(),float(tol["utility_abs"]))
            changed = reference.conditional_policy_value(logits,1-q,top,fees,risk)
            assert torch.equal(changed["terminal_probability"],result["terminal_probability"])
            assert changed["actual_backbone_calls"] == 0
            independence.append({"profile":profile["name"],"risk":risk,"future_quality_not_in_law":True,
                                 "noncontiguous_checked":top.decisions>1})
    emit("full_gradient_and_complete_path_scores", gradients)
    emit("central_finite_differences", fds)
    emit("observation_separation_and_layout", independence)
    top, x, q, theta, fees = inputs(fixture["profiles"][0], fixture)
    z = reference.observed_logits(theta,x,top)
    call = lambda zz=z,qq=q,ff=fees,risk="neutral": reference.conditional_policy_value(zz,qq,top,ff,risk)
    config = vars(top.budget)
    def bad_budget(**update):
        return lambda: budget.Budget(**{**config,**update})
    def nonfinite_theta():
        bad = theta.clone(); bad[0] = math.nan
        return reference.observed_logits(bad,x,top)
    cases = {
        "budget_bool":bad_budget(total=True), "budget_float":bad_budget(total=20.0),
        "budget_exceeds_2pow53":bad_budget(total=2**53+2),"budget_below_reserve":bad_budget(total=4),
        "grid_zero":bad_budget(grid_steps=0),"grid_above_64":bad_budget(grid_steps=65),
        "policy_cost_zero":bad_budget(policy=0),"field_cost_zero":bad_budget(field=0),
        "negative_output_cost":bad_budget(output=-1),
        "fee_float":lambda:call(ff=budget.Fees(init=.02)),
        "fee_negative":lambda:call(ff=budget.Fees(init="-1")),
        "fee_nonfinite_string":lambda:call(ff=budget.Fees(init="NaN")),
        "fee_total_above_one":lambda:call(ff=budget.Fees(init="2")),
        "fee_positive_underflow":lambda:call(ff=budget.Fees(init="1e-400",policy="0",field="0",output="0")),
        "features_requires_grad":lambda:reference.observed_logits(theta,x.clone().requires_grad_(),top),
        "quality_requires_grad":lambda:call(qq=q.clone().requires_grad_()),
        "theta_wrong_size":lambda:reference.observed_logits(theta[:-1],x,top),
        "theta_nonfinite":nonfinite_theta,
        "logits_wrong_shape":lambda:call(zz=z[...,:1]),
        "logits_above_bound":lambda:call(zz=torch.full_like(z,2)),
        "logits_float32":lambda:call(zz=z.float()),
        "logits_meta_device":lambda:call(zz=torch.empty(z.shape,dtype=torch.float64,device="meta")),
        "quality_wrong_shape":lambda:call(qq=q[:,:-1]),
        "quality_negative":lambda:call(qq=torch.full_like(q,-.1)),
        "quality_above_one":lambda:call(qq=torch.full_like(q,1.1)),
        "unknown_risk_token":lambda:call(risk="1e-400"),
        "float_risk_token":lambda:call(risk=0.0),
    }
    assert set(cases) == set(fixture["invalid_cases"])
    rejected = []
    for name in fixture["invalid_cases"]:
        try:
            cases[name]()
        except (ValueError,TypeError) as exc:
            rejected.append({"case":name,"exception":type(exc).__name__,"message":str(exc)})
        else:
            raise AssertionError("not rejected: "+name)
    emit("invalid_input_rejections", rejected)


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--output",required=True)
    args = parser.parse_args(); target = Path(args.output)
    if target.exists(): raise FileExistsError("refuse existing output")
    target.parent.mkdir(parents=True,exist_ok=True)
    record = {"schema":"hepta.finish-hazard.engineering-result.v1","status":"running",
              "scientific_artifacts_examined":False,"training":False,"groups":[],
              "python_optimization":sys.flags.optimize}
    def save():
        target.write_text(json.dumps(safe(record),indent=2,allow_nan=False)+"\n")
    def emit(name, results):
        record["groups"].append({"name":name,"passed":True,"results":results}); save()
    start = time.monotonic(); save()
    try:
        if sys.flags.optimize:
            raise RuntimeError("assertion checks require optimization level zero")
        global torch, budget, reference
        import torch
        torch.set_num_threads(1)
        rng_before = torch.random.get_rng_state().clone()
        budget, reference, fixture, raw = load_sources(Path(__file__).resolve().parent)
        record.update(python=platform.python_version(),numpy=importlib.metadata.version("numpy"),
                      torch=torch.__version__,threads=torch.get_num_threads(),
                      source_sha256={name:hashlib.sha256(data).hexdigest() for name,data in raw.items()})
        run_groups(fixture, emit)
        assert len(record["groups"]) == 6
        assert len(record["groups"][2]["results"]) == 12
        assert len(record["groups"][3]["results"]) == 240
        assert len(record["groups"][5]["results"]) == 27
        assert torch.equal(torch.random.get_rng_state(),rng_before)
        for name,data in raw.items():
            if (Path(__file__).resolve().parent/name).read_bytes() != data:
                raise ValueError("source changed during gate: "+name)
        record["source_identity_after_verified"] = True
        record.update(status="passed",rng_state_unchanged=True,full_gradient_cohorts=12,
                      finite_difference_pairs=240,rejections=27,actual_backbone_calls=0)
    except BaseException:
        record.update(status="failed",traceback=traceback.format_exc(),partial=TRACE)
    record["elapsed_seconds"] = time.monotonic()-start; save()
    print(json.dumps({"status":record["status"],"completed_groups":len(record["groups"]),
                      "elapsed_seconds":record["elapsed_seconds"]}))
    return 0 if record["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

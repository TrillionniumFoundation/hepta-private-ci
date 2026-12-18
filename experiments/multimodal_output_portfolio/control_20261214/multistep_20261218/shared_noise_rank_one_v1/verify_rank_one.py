"""Independent quadrature and exact geometry audit for frozen rank-one source."""
import argparse
from functools import lru_cache
import hashlib
import importlib.util
import json
import os
from fractions import Fraction as F
from pathlib import Path
import sys
import time
import mpmath as mp

mp.mp.dps = 70
ROWS = []
PORTFOLIOS = []
LOG = None


def number(value):
    if type(value) is F:
        return mp.mpf(value.numerator) / value.denominator
    if type(value) is float:
        return mp.mpf(value)
    return mp.mpf(value)


def record(name, ok, **detail):
    row = dict(name=name, passed=bool(ok), **detail)
    ROWS.append(row)
    LOG.write(json.dumps(row,ensure_ascii=False)+"\n")
    LOG.flush()
    os.fsync(LOG.fileno())


def close(name, got, expected, tolerance="2e-12", **detail):
    error = abs(number(got)-number(expected))
    record(name, error <= mp.mpf(tolerance), got=str(got),
           expected=mp.nstr(expected, 72), error=mp.nstr(error, 72),
           tolerance=tolerance, **detail)


@lru_cache(maxsize=64)
def independent_mass(h, t, mu, sigma):
    h, t, mu, sigma = map(number, (h, t, mu, sigma))
    density = lambda u: (h*mp.exp(-(h-mu*u)**2/(2*sigma**2*u))
                          / (sigma*mp.sqrt(2*mp.pi*u**3)))
    mass = mp.quad(density, [0, t/32, t/8, t/2, t])
    variance = sigma**2*t
    norm = mp.sqrt(2*mp.pi*variance)
    def killed(z):
        tilt = mp.exp(mu*z/sigma**2-mu**2*t/(2*sigma**2))
        return tilt*(mp.exp(-z*z/(2*variance))
                     -mp.exp(-(z-2*h)**2/(2*variance)))/norm
    survival = mp.quad(killed, [-mp.inf, 0, h])
    return mass, survival


def reference_ce(atoms, weights, eta, complementary):
    values = [(p, mp.mpf(int(all(mask))) if complementary
               else sum((w for w, yes in zip(weights, mask) if yes), mp.mpf(0)))
              for mask, p in atoms]
    if eta == 0:
        return sum((p*r for p, r in values), mp.mpf(0))
    return -mp.log(sum((p*mp.exp(-eta*r) for p, r in values), mp.mpf(0)))/eta


def check_laws(core):
    cases = [(h, F(1), mu, F(1)) for h in (F(1,4), F(1), F(2))
             for mu in (F(-1,2), F(0), F(1,2))]
    cases += [(F(1,8), F(1,2), F(1), F(1,2)),
              (F(4), F(2), F(-1), F(2))]
    for i, args in enumerate(cases):
        h, t, mu, sigma = map(number, args)
        hit, survive = independent_mass(*args)
        close(f"law-{i}-normalization", hit+survive, mp.mpf(1), "1e-35")
        close(f"law-{i}-hit-cdf", core.hit_cdf(*args), hit)
        close(f"law-{i}-survival", 1-core.hit_cdf(*args), survive)
        midpoint = t/2
        density = h*mp.exp(-(h-mu*midpoint)**2/(2*sigma*sigma*midpoint))
        density /= sigma*mp.sqrt(2*mp.pi*midpoint**3)
        close(f"law-{i}-density", core.hit_density(args[0], args[1]/2, args[2], args[3]), density)
        for j, z in enumerate((-h, h/2, h)):
            variance = sigma*sigma*t
            ref = mp.exp(mu*z/sigma**2-mu**2*t/(2*sigma**2))
            ref *= (mp.exp(-z*z/(2*variance))-mp.exp(-(z-2*h)**2/(2*variance)))
            ref /= mp.sqrt(2*mp.pi*variance)
            close(f"law-{i}-killed-{j}", core.killed_density(args[0], args[1], float(z),
                                                          args[2], args[3]), ref)
    close("zero-time", core.hit_cdf(F(1), F(0), F(0), F(1)), mp.mpf(0))


def check_tiny_time(core):
    t = 1e-200
    exact_t = number(t)
    log_f = -mp.log(2*mp.pi)/2-3*mp.log(exact_t)/2-1/(2*exact_t)
    record("tiny-time-hit-rounds-to-zero",core.hit_density(1,t,0,1)==0
           and log_f < -1075*mp.log(2),reference_log=mp.nstr(log_f,72))
    reference = 1/mp.sqrt(2*mp.pi*exact_t)
    ratio = number(core.killed_density(1,t,0,0,1))/reference
    close("tiny-time-killed-relative",ratio,mp.mpf(1),"2e-12",
          omitted_image_relative_bound_log=mp.nstr(-2/exact_t,72))
    close("tiny-time-absorbing-boundary",core.killed_density(1,t,1,0,1),mp.mpf(0))


def check_portfolios(core):
    cells = tuple(core.Cell(F(0), h, F(1), F(0), F(1), F(0))
                  for h in (F(1,2), F(1)))
    weights = (mp.mpf(2)/5, mp.mpf(3)/5)
    for mu in (F(-1,2), F(0), F(1,2)):
        for t in (F(1,2), F(1), F(2)):
            p1 = independent_mass(F(1,2), t, mu, F(1))[0]
            p2 = independent_mass(F(1), t, mu, F(1))[0]
            joint = [((False,False), 1-p1), ((True,False), p1-p2), ((True,True), p2)]
            independent = [((False,False),(1-p1)*(1-p2)), ((False,True),(1-p1)*p2),
                           ((True,False),p1*(1-p2)), ((True,True),p1*p2)]
            actual_joint = core.nested_completion(cells, t, mu, F(1))
            actual_independent = core.false_independent_completion(cells, t, mu, F(1))
            for eta in (F(0), F(1,8), F(1), F(2)):
                entry = dict(mu=str(mu), time=str(t), eta=str(eta),
                             probabilities=[mp.nstr(p1,72),mp.nstr(p2,72)])
                for complement in (False, True):
                    metric = "both_required" if complement else "additive"
                    refs = [reference_ce(a, weights, number(eta), complement)
                            for a in (joint, independent)]
                    got = [core.certainty_equivalent(a, (.4,.6), float(eta), complement)
                           for a in (actual_joint, actual_independent)]
                    key = f"{mu}/{t}/{eta}/{metric}"
                    for label, value, expected in zip(("common","independent"),got,refs):
                        close(key+"/"+label, value, expected)
                    if complement:
                        direction = refs[0] >= refs[1]-mp.mpf("1e-60")
                    else:
                        direction = refs[0] <= refs[1]+mp.mpf("1e-60")
                    record(key+"/direction", direction, difference=mp.nstr(refs[0]-refs[1],72))
                    entry[metric] = dict(common=got[0], independent=got[1],
                                        reference_difference=mp.nstr(refs[0]-refs[1],72))
                PORTFOLIOS.append(entry)
    for label, levels in (("unique",(F(1,2),F(1),F(3,2),F(2))),
                          ("tie",(F(1,2),F(1,2),F(1),F(2)))):
        cs = tuple(core.Cell(F(0),h,F(1),F(0),F(1),F(0)) for h in levels)
        atoms = core.nested_completion(cs, F(1), F(0), F(1))
        expected_masks = {tuple(False for _ in levels)}
        expected_masks.update(tuple(h <= level for h in levels) for level in levels)
        record(label+"/support", set(mask for mask,_ in atoms)==expected_masks,
               atoms=atoms, expected_size=len(set(levels))+1)
        for i, level in enumerate(levels):
            marginal = sum(p for mask,p in atoms if mask[i])
            close(label+f"/marginal-{i}", marginal,
                  independent_mass(level,F(1),F(0),F(1))[0])


def check_exact_geometry(core):
    cells = (core.Cell(F(-1),F(0),F(2),F(-2),F(1),F(1)),
             core.Cell(F(0),F(1,2),F(1),F(0),F(1),F(1)))
    got = core.event_contract(cells,F(3),F(1),F(1))
    expected = dict(level=F(1,2),winners=(0,1),reset_fee=F(2),total_rate=F(2),
                    cap=F(0),hit_state=(F(-2),F(0)),hit_budget_at_cap=F(1),
                    timeout_budget=F(3),delivery_reserve=F(1))
    record("joint-fee-exact-contract",got==expected,actual=repr(got),expected=repr(expected))
    close_cell = core.Cell(F(0),F(1,2)+F(1,10**20),F(1),F(0),F(1),F(1))
    near = core.event_contract((cells[0],close_cell),F(4),F(1),F(1))
    record("rational-near-tie-is-not-simultaneous",near["winners"]==(0,),
           actual=repr(near),float_equal=float(cells[0].level)==float(close_cell.level))
    expected_ladder = ((F(1,2),(0,1)),(F(1),(1,)),(F(3,2),(0,1)),(F(2),(1,)))
    ladder = core.ladder_events(cells,F(2))
    record("two-distinct-reset-ladders",ladder==expected_ladder,actual=repr(ladder))
    for budget in (F(3),F(7,2),F(4),F(5)):
        event = core.event_contract(cells,budget,F(1),F(1))
        record("reserve/"+str(budget),event["hit_budget_at_cap"]>=1
               and event["timeout_budget"]>=1 and event["cap"]>=0,actual=repr(event))
    try:
        core.event_contract(cells,F(5,2),F(1),F(1))
    except ValueError as error:
        record("insufficient-joint-fee",True,reason=str(error))
    else:
        record("insufficient-joint-fee",False)


def main():
    global LOG
    parser = argparse.ArgumentParser()
    parser.add_argument("--core",type=Path,required=True)
    parser.add_argument("--core-sha256",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    raw = args.core.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=args.core_sha256:
        raise ValueError("Frozen core identity mismatch")
    args.output.mkdir(exist_ok=False)
    LOG = (args.output/"CHECKS.jsonl").open("x")
    start = time.perf_counter()
    spec = importlib.util.spec_from_file_location("frozen_rank_one",args.core)
    core = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = core
    spec.loader.exec_module(core)
    failure = None
    try:
        check_laws(core)
        check_tiny_time(core)
        check_portfolios(core)
        check_exact_geometry(core)
        if args.core.read_bytes()!=raw:
            raise ValueError("Core modified during audit")
    except Exception as error:
        failure = type(error).__name__+": "+str(error)
    LOG.close()
    result = dict(schema="shared-noise-rank-one-finite-audit-v1",precision=70,
                  core_sha256=args.core_sha256,checks=len(ROWS),
                  passed=sum(r["passed"] for r in ROWS),failure=failure,
                  portfolio_rows=len(PORTFOLIOS),wall_seconds=time.perf_counter()-start,
                  model_forwards=0,trained_parameters=0,
                  scope="finite known-law numerical checks, not a uniform float enclosure or natural-law fit")
    for name,value in (("RESULT.json",result),("PORTFOLIOS.json",PORTFOLIOS)):
        (args.output/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(result,ensure_ascii=False))
    return 0 if failure is None and result["checks"]==315 and result["passed"]==315 else 4


if __name__=="__main__":
    sys.exit(main())


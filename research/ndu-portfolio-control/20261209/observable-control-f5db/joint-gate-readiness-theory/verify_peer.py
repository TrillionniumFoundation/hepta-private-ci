"""Pure rational peer checks. No gate import, model call, OS issue or alpha."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path

S = 1 << 64
B = F(14889869210549701, 345873152871063405088200)
UN, UR = F(8, 19) + B, F(27, 20)

def require(ok, message):
    if not ok:
        raise ValueError(message)

def serial(x):
    if isinstance(x, F):
        return {"fraction": str(x), "decimal": float(x)}
    if isinstance(x, dict):
        return {k: serial(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [serial(v) for v in x]
    return x

def profile():
    upper = [F(16, 19), F(8, 9), F(16, 17), F(1)]
    r = [F(1, 19), F(1, 18), F(1, 17)]
    bias, checks, means = F(), 0, [None] * 3
    for t in (2, 1, 0):
        masses = [(1-r[t])*r[t]**(n-1) for n in range(1, 5)] + [r[t]**4]
        require(sum(masses, F()) == 1, "mass")
        means[t] = sum((n*p for n, p in enumerate(masses, 1)), F())
        tail = upper[t] * (r[t]/2)**5
        for j in range(65):
            z = upper[t+1] * (F(1, 2)+F(j, 128))
            actual = sum((p*upper[t]*(1-(1-z/upper[t+1])**n)
                          for n, p in enumerate(masses, 1)), F())
            target = z/(1+z/16)
            defect = target * (r[t]*(1-z/upper[t+1]))**5
            require(target-actual == defect and 0 <= defect <= tail, "bias")
            checks += 1
        bias = bias/(1+upper[t+1]/32)**2 + tail
    require(bias == B and checks == 195, "uniform B")
    leaves, cores = F(1), F()
    for m in means:
        leaves *= m
        cores += leaves
    return {"checks": checks, "B": bias, "expected_outputs": 8*leaves, "expected_core": 8*cores}

def step(values, z, u):
    factors = [1-z/(u*(1 << j)) for j in range(13)]
    require(z <= u and min(factors) >= 0, "increment bound")
    return [v*f.numerator//f.denominator for v, f in zip(values, factors, strict=True)]

def mix(values):
    return F(sum(values), 13*S)

def constant(z, u):
    values, previous = [S]*13, F(1)
    for n in range(1, 2049):
        values = step(values, z, u)
        capital = mix(values)
        if capital >= 80:
            return {"first": n, "previous": previous, "capital": capital}
        previous = capital
    return {"first": None, "capital": previous}

def jensen():
    lo = F(474836454585, 140737488355328)
    hi = F(949672909171, 281474976710656)
    def crossed(v):
        d = v.denominator*4096
        return sum((d+v.numerator*(1 << (12-j)))**2048 for j in range(13)) >= 1040*d**2048
    require(not crossed(lo) and crossed(hi) and hi-lo == F(1, 1 << 48), "Jensen")
    return {"lo": lo, "hi": hi, "ndu_lo": B+UN*lo, "ndu_hi": B+UN*hi,
            "risk_lo": UR*lo, "risk_hi": UR*hi}

def stopping():
    minimum = S
    for _ in range(2048):
        minimum = minimum*4095//4096
    require(minimum == 11187832869442218566, "nonzero lower bound")
    ndu, risk, raw = [S]*13, [S]*13, [S]*13
    tn = tr = None
    total = F()
    for n in range(1, 205):
        zn = -F(8, 19)+B if n <= 11 else UN
        zr = F() if n <= 100 else -F(9, 10)
        total += zn
        raw = step(raw, zn, UN)
        if tn is None:
            ndu = step(ndu, zn, UN)
            if mix(ndu) >= 80:
                tn = n
        if tr is None:
            risk = step(risk, zr, UR)
            if mix(risk) >= 80:
                tr = n
        if tn is not None and tr is not None:
            require(tn == 10 and tr == 114 and total/n > 0 and mix(raw) < 1, "latch")
            return {"minimum_component_integer": minimum, "minimum_component_capital": F(minimum, S),
                    "N_first": tn, "R_first": tr, "N_capital": mix(ndu), "R_capital": mix(risk),
                    "N_entire_stopping_mean": total/n, "N_unlatched_capital": mix(raw),
                    "sequence_is_deterministic_algebra_not_a_population_law": True}
    raise ValueError("missing latch")

def main(output):
    n = constant(F(-5070715956396523, 576460752303423488)+B, UN)
    r = constant(F(-250909814249381, 11258999068426240), UR)
    s = constant(F(589315428117693, 22517998136852480), UR)
    require(n["first"] == 334 and r["first"] == 422 and s["first"] is None, "crossing")
    require(n["capital"] == F(4834169553884738483623, 59951918239556042752)
            and r["capital"] == F(19401666139467257533935, 239807672958224171008)
            and s["capital"] == F(1834711020828810575, 3746994889972252672), "Q64 capital")
    result = {"status": "passed", "profile": profile(), "constant_counterfactuals": {"N": n, "RB": r, "sampled": s},
              "jensen": jensen(), "stopping": stopping(), "NN": 0, "OS_issues": 0, "alpha": 0}
    with Path(output).open("x") as stream:
        json.dump(serial(result), stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"status": "passed", "output": output, "NN": 0, "alpha": 0}))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    main(parser.parse_args().output)

"""未知噪声分布、随机左右顺序、允许自适应停止的合成问询。"""
from dataclasses import dataclass
from math import atan, comb, exp, pi
from pathlib import Path
import json
import numpy as np
from inverse import premium, invert, DGOOD, COST, PRICE

if not __debug__:
    raise SystemExit("assertions required")

ALPHA_DEN = 20


def sign(wins, n, stage):
    """只用整数的充分检验。两个任务、每轮两个位置、每个位置两个方向。"""
    assert n > 0 and 0 <= wins <= n and stage >= 1
    den = 8 * ALPHA_DEN * stage * (stage+1)
    m = ((n + 1) * den).bit_length()
    delta = 2*wins - n
    if 5*delta*delta < 7*n*m:
        return 0
    return 1 if delta > 0 else -1


def response(gap, kind):
    """先固定内容，再随机左右位置。返回目标为左和目标为右时各自被选择的概率。"""
    if kind == "cauchy":
        bias = .065
        cdf = lambda z: .5 + atan(z / .08) / pi
    elif kind == "asymmetry":
        bias = -.075
        cdf = lambda z: 1. - exp(-exp(z / .105))
    else:
        raise ValueError("unknown synthetic population")
    return cdf(bias + gap), 1. - cdf(bias - gap)


@dataclass
class Experiment:
    rng: np.random.Generator
    kind: str
    target: float
    count: int = 0

    def draw(self, quote, n, fixed_first=False):
        first, second = response(self.target - quote, self.kind)
        n1 = n if fixed_first else int(self.rng.binomial(n, .5))
        self.count += n
        return int(self.rng.binomial(n1, first) + self.rng.binomial(n-n1, second))

    def interval(self, eps, price=False, fixed_first=False):
        stage = 1
        lo = 0.
        hi = DGOOD if price else DGOOD/2.
        history = []
        if price:
            # 额外的上界试探沿用同一阶段误差分配，不假设已知单位价格上限。
            while True:
                size = 256 << (stage-1)
                top = self.draw(hi, size, fixed_first)
                decisions = sign(top, size, stage)
                history.append(dict(stage=stage, points=[hi], n=size, wins=[top],
                                    signs=[decisions], bracket=True))
                stage += 1
                if decisions == -1:
                    break
                hi *= 2.
                if stage > 24:
                    raise ArithmeticError("no supported price bracket")
        while hi-lo > eps:
            points = [lo+(hi-lo)/3., hi-(hi-lo)/3.]
            wins, n = [0, 0], 0
            while True:
                more = max(n, 32)
                n += more
                verdicts = []
                for j, quote in enumerate(points):
                    wins[j] += self.draw(quote, more, fixed_first)
                    verdicts.append(sign(wins[j], n, stage))
                if any(verdicts):
                    break
                if n >= (1 << 24):
                    raise ArithmeticError("no sign separation")
            for quote, s in zip(points, verdicts):
                if s == 1:
                    lo = max(lo, quote)
                elif s == -1:
                    hi = min(hi, quote)
            if lo >= hi:
                raise ArithmeticError("inconsistent signs")
            history.append(dict(stage=stage, points=points, n=n, wins=wins,
                                signs=verdicts, interval=[lo, hi]))
            stage += 1
        return lo, hi, history


def run(seed, kind, fixed_first=False, details=False):
    rng = np.random.default_rng(seed)
    risk = Experiment(rng, kind, premium(1.))
    price = Experiment(rng, kind, COST*PRICE)
    a, b, rg = risk.interval(.04, fixed_first=fixed_first)
    l, h, pg = price.interval(.03, price=True, fixed_first=fixed_first)
    stat = dict(gamma=(invert(premium, b), invert(premium, a) if a > 0 else None),
                price=(l/COST, h/COST), counts=[risk.count, price.count],
                covered=bool(a <= risk.target <= b and l <= price.target <= h))
    if details:
        stat.update(risk_history=rg, price_history=pg)
    return stat


def verify_logs(record):
    for j, key in enumerate(("risk_history", "price_history")):
        logs = record[key]
        assert sum(len(row["wins"])*row["n"] for row in logs) == record["counts"][j]
        for step in logs:
            n = step["n"]
            den = 8*ALPHA_DEN*step["stage"]*(step["stage"]+1)
            for k, s in zip(step["wins"], step["signs"], strict=True):
                assert s == sign(k, n, step["stage"])
                if s:
                    assert s*(2*k-n) > 0
                    assert 2**n >= den*(n+1)*comb(n, k)


def assess():
    result = {}
    for kind in ("cauchy", "asymmetry"):
        primary = run(93104, kind, details=True)
        verify_logs(primary)
        naive = run(93104, kind, fixed_first=True)
        assert primary["covered"] and not naive["covered"]
        trials = [run(seed, kind) for seed in range(101, 165)]
        counts = [sum(t["counts"]) for t in trials]
        critical = [t["covered"] for t in trials]
        result[kind] = dict(seed=93104, randomized=primary, fixed_first=naive,
                            extra_runs=len(trials), covered=sum(critical),
                            total_count_range=[min(counts), int(np.median(counts)), max(counts)])
    return result


if __name__ == "__main__":
    data = assess()
    Path(__file__).with_name("sequential.json").write_text(
        json.dumps(data, allow_nan=False, indent=2) + "\n")
    for kind, values in data.items():
        brief = {k: v for k, v in values["randomized"].items() if "history" not in k}
        print(kind, brief, values["fixed_first"], values["covered"], values["total_count_range"])

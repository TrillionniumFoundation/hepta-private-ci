"""Cache-free checks of the arithmetic bounds and public, per-file summaries."""
from fractions import Fraction as F
from pathlib import Path
import json
import math

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "causal_hialex_online_20261229" / "LOCALITY.json"


def check(ok):
    if not ok:
        raise ArithmeticError("bound or summary")


def main():
    data = json.loads((HERE/"RESULTS.json").read_bytes())
    old = json.loads(OLD.read_bytes())
    Q, U = 1 << 48, 1 << 72
    R = F(97,100)
    max_state, max_cost = 24900*Q, 745*Q
    check(max_state < 2**63 and ((97*max_state+50)//100)+max_cost == 24898*Q)
    check(97*99+50 == 9653 and 97*(max_state//100)+96+max_cost < 2**63)
    quant = 1/((1-R)*Q)
    high = 1/((1-R)*U)
    host_round = F(1,2**39)
    local = 24900*abs(F(.97)-R)+2*host_round
    check(24898+local < 24900)
    fp = local/(1-R)
    max_logit = quant+fp+host_round
    # The integer audit is independent of JSON decimal displays.
    segments = ("whole","initial","tail")
    arms = ("warm_fade","reset_fade")
    groups = ("development","HeptaBao","HeptaKernel")
    files = []
    for group in groups:
        current = data["groups"][group]
        rows = current["files"]
        for row, ref in zip(rows,old["groups"][group]["files"],strict=True):
            check(row["index"] == len(files) and row["pilot"] == row["windows"]//2 and
                  row["scored"] == row["windows"]-row["pilot"])
            files.append(row)
            for a in arms:
                record = row[a]
                i = old["arms"].index(a)
                check(record["peak_state_q48"] <= max_state)
                check(F(record["max_integer_q72_gap_units"],U) <= quant+high)
                check(0 <= max(record["max_fp64_logit_gap_by_role"]) <= max_logit)
                for key in segments:
                    gap = abs(record[key]["fp64"]-ref[key][i])
                    check(gap <= record["max_archive_gap"] < 1e-11)
                    check(0 <= record[key]["max_nats_gap"] < 1e-10)
    check(len(files) == 51 and sum(item["scored"] for item in files) == 708)
    check(data["calls"] == 2*320*sum(item["windows"] for item in files) == 904320)
    for batch in [data["groups"][name] for name in groups]+[dict(files=files,summary=data["totals"])]:
        f, summary = batch["files"], batch["summary"]
        check(len(f) == summary["files"])
        for section in segments:
            for method in ("q48","fp64"):
                s = summary[section][method]
                w, r = [[item[a][section][method] for item in f] for a in arms]
                d = [x-y for x,y in zip(r,w,strict=True)]
                for key,values in (("warm",w),("reset",r),("reset_minus_warm",d)):
                    check(abs(math.fsum(values)/len(values)-s[key]) < 1e-14)
                check(s["warm_wins"] == sum(x>1e-10 for x in d) and
                      s["warm_losses"] == sum(x< -1e-10 for x in d))
    exact_gap = max(F(row[a]["max_integer_q72_gap_units"],U) for row in files for a in arms)
    return dict(files=len(files),calls=data["calls"],upper_state=max_state,observed_raw_gap_q72=float(exact_gap),
                observed_gap_plus_q72_bound=float(exact_gap+high),rounding_bound_q48=float(quant),
                rounding_bound_q72=float(high),fp64_state_bound=float(fp),
                host_q48_logit_bound=float(max_logit),ideal_score_bound=float(2*max_logit))


if __name__ == "__main__":
    print(json.dumps(main(),sort_keys=True,indent=2,allow_nan=False))

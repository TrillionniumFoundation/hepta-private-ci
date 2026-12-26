"""Offline arithmetic verification of the saved results. No network, checkpoints or fitting."""
from pathlib import Path
from fractions import Fraction as F
from hashlib import sha256
import json


def review(cert, n, s):
    cells = cert["cells"]
    assert len(cells)==cert["n_intervals"]
    assert cells[0][0]==-s and cells[-1][1]==3*s
    assert all(a<b for a,b,u in cells)
    assert all(a[1]==b[0] for a,b in zip(cells,cells[1:]))
    assert cert["bound_denominator"]==s*n
    upper = F(max(z for a,b,z in cells),n*s)
    lower = F(cert["j_lower_trillionths"],10**12)
    assert upper==F(cert["upper_exact"]) and lower<=upper
    assert 0<=upper-lower==F(cert["gap_upper_exact"])<F(112,10**8)
    assert -1<=F(cert["eta"])<=3
    assert lower-1e-15<=cert["metrics"]["J"]<=lower+1.001e-12
    return lower,upper


def identity(m):
    assert abs(m["J"]-m["mean"]+m["pooled_CVaR95"]/4+m["calls"]/100)<1e-12
    assert 1<=m["calls"]<=7


def main():
    base=Path(__file__).resolve().parent
    results=json.loads((base/"results.json").read_bytes())
    controls=json.loads((base/"screen_results.json").read_bytes())
    assert not results["smoke"] and not controls["smoke"]
    for file,pin in {**results["source"],"screen.py":controls["source"]}.items():
        raw=(base/file).read_bytes()
        assert len(raw)==pin["bytes"] and sha256(raw).hexdigest()==pin["sha256"]
    review(results["development"],16,results["lattice"])
    assert F(results["development"]["eta"])==F(results["frozen_eta"])
    n=1
    for panel,study in results["panels"].items():
        screen=controls[panel]
        assert sum(screen["privileged"].values())==sum(screen["causal"].values())==controls["pairs"]
        for label,law in study["laws"].items():
            assert law["audit"]["worlds"]==64
            lo,hi=review(law["full"],64,results["lattice"])
            rlo,rhi=review(law["restricted"],64,results["lattice"])
            assert lo>=rhi and rlo<=hi
            n+=2
            for key,row in law["table"].items():
                identity(row)
                assert row["J"]<=hi+1e-14
                if key in ("e6","forced_terminal"):
                    assert row["J"]<=rhi+1e-14
            for key,row in screen[label].items():
                identity(row)
                if key in ("privileged","suffix") or (label=="learned" and key=="causal"):
                    assert row["worlds_violating_guard"]==0
                    assert row["delta"]["mean"]>=0 and row["delta"]["calls"]<=0
                    assert row["delta"]["J"]>=0 and row["delta"]["pooled_CVaR95"]<=0
    print("Verified source identities, interval partitions, arithmetic and summaries for",n,"certificates.")
    print("Full Bellman recomputation requires run.py and the pinned E6 files.")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    main()

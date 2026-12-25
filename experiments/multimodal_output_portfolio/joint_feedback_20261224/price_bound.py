"""Target-aware bounds for every activation set, including integer rounding."""
import argparse
import io
import json
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import zipfile

from allocation import MASKS
from prepare import BANK,BANK_JSON,bound
from saved import quality,decode


def exact_bound(options,targets,sign):
    base = [quality(0,options[0][sign+1],targets[0])]
    changes = [F(0)]
    for m,D in enumerate((255,65535,255),1):
        x = options[m][0]
        t = targets[m]
        step = options[m][1 if m==2 else 2]-x
        den = len(x)*D**2
        b = F(2*int(step@(t-x)),den)
        h = F(int(step@step),den)
        arg = min(1,max(0,b/(2*h))) if h else F(0)
        gain = b*arg-h*arg*arg
        # Per-coordinate error to nearest integer <= 1/2. A sharper bound uses the
        # maximum residual at the two endpoints, since |t-x-a*d| is convex.
        import numpy as np
        changing = (step!=0)
        radius = np.maximum(abs(t-x),abs(t-(x+step)))
        # Two binary64 operations with integral |x|,|d| <= 65535 cost < 2^-32
        # in absolute value on the unit interval, in addition to integer rounding.
        eps = F(1,2)+F(1,2**32)
        rounding = (2*eps*int(radius[changing].sum())+eps*eps*int(changing.sum()))/den
        q = quality(m,x,t)
        base.append(q)
        changes.append(min(1-q,gain+rounding))
    records = []
    for mask in MASKS[1:]:
        better = [q+z*flag for q,z,flag in zip(base,changes,(0,*mask))]
        cap = (sum(better)-sum(base))/8+(min(better)-min(base))/2
        delta = F(sum(a*b for a,b in zip(mask,[8,8,16]))-1,256)
        records.append((cap,delta))
    return records


def study(bank,media):
    rows = {}
    with zipfile.ZipFile(io.BytesIO(bound(bank.read_bytes(),BANK))) as z:
        people=json.loads(bound(z.read("BANK_MANIFEST.json"),BANK_JSON))["packets"]
        for i,p in enumerate(people):
            target = [decode(m,bound(z.read(r["name"]),r["sha256"])) for m,r in enumerate(p["targets"])]
            with zipfile.ZipFile(media/f"media_{i:02d}.zip") as x:
                options = [[decode(m,x.read(f"m{m}_v{k}")) for k in range(3)] for m in range(4)]
                for sign in (0,1):
                    rows[i,sign] = exact_bound(options,target,sign)
    result = {}
    for group,cases in [("train",range(8,16)),("evaluation",range(8))]:
        sample = [rows[key] for key in product(cases,(0,1))]
        bounds = []
        for j,mask in enumerate(MASKS[1:]):
            margin = min(r[j][1]-r[j][0] for r in sample)
            ratio = max(r[j][0]/r[j][1] for r in sample)
            bounds.append(dict(mask=list(mask),strict=sum(r[j][1]>r[j][0] for r in sample),
                               minimum_stop_margin=float(margin),exact_margin=str(margin),
                               maximum_price_bound=float(ratio),exact_price_bound=str(ratio)))
        result[group] = dict(masks=bounds, comparisons=7*len(sample),
                             all_actions_dominated=sum(all(a<b for a,b in r) for r in sample),
                             total_observations=len(sample),
                             maximum_price_bound=max(v["maximum_price_bound"] for v in bounds))
    return result


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    for k in ("bank","media","result"):
        ap.add_argument(k,type=Path)
    a = ap.parse_args()
    with a.result.open("x") as f:
        print(json.dumps(study(a.bank,a.media),sort_keys=True,allow_nan=False,indent=2),file=f)

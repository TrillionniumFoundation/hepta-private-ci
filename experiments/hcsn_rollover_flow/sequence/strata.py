"""Paired gap range over old/new evaluation sets, seed cohorts and two measures."""
from fractions import Fraction as Q
import csv
import io
import json
from pathlib import Path
import sys

from sequence.fresh_check import TASKS

D=Path(__file__).resolve().parent


def scores(stem,mode,split):
    meta,_,*rows=map(lambda x:json.loads(x,parse_float=Q),(D/(stem+".jsonl")).read_text().splitlines())
    counts=[n//24 for n,_ in meta["data"][2:][split]]
    assert len(counts)==17 and sum(counts) in (153,243)
    return {r["seed"]:r["files"][split] for r in rows if "seed" in r and r["mode"]==mode},counts


def summarize():
    output=io.StringIO()
    writer=csv.writer(output,lineterminator="\n")
    writer.writerow("family,ref,competitor,min_gap,max_gap,negative_cells,positive_cells,min_leave_seed,max_leave_seed,strict_order".split(","))
    for family,ref,modes,seeds,_ in TASKS:
        for competitor in modes:
            if ref==competitor:
                continue
            corners=[]
            omit=[]
            for stem,split in ((family,slice(None)),("fresh_"+family,slice(None)),
                               ("panel_"+family,slice(17)),("panel_"+family,slice(17,None))):
                a,n=scores(stem,ref,split)
                b,n2=scores(stem,competitor,split)
                assert n==n2 and a.keys()==b.keys() and len(a)==len(seeds)
                for weights in ([1]*17,n):
                    diffs=[sum(w*(x-y) for w,x,y in zip(weights,a[s],b[s],strict=True))/sum(weights) for s in sorted(a)]
                    corners.append(sum(diffs)/len(diffs))
                    omit.extend((sum(diffs)-x)/(len(diffs)-1) for x in diffs)
            fmt=lambda x:f"{float(x):.9f}"
            writer.writerow([family,ref,competitor,fmt(min(corners)),fmt(max(corners)),
                sum(v<0 for v in corners),sum(v>0 for v in corners),fmt(min(omit)),fmt(max(omit)),
                "reference" if max(corners)<0 else "competitor" if min(corners)>0 else "variable"])
    return output.getvalue()


if __name__=="__main__":
    assert __debug__
    data=summarize()
    f=D/"strata.csv"
    if "--write" in sys.argv:
        f.write_text(data)
    assert f.read_text()==data and len(data.splitlines())==14
    print("Checked 13 contrasts on eight corners, including paired seed deletions.")

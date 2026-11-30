"""Audit the per-class receipts and aggregate shared-writer evaluation."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean, median
import zipfile

def summarize(folder):
    out={}; clocks={}
    for file in sorted(folder.glob("*.json")):
        if file.name=="processes.json":continue
        result=json.loads(file.read_text());arm=result["arm"];seed=result["seed"]
        clocks[arm+str(seed)]={k:result[k] for k in ("load_s","path_encode_s","raster_encode_s","total_s")}
        for view,rs in result["results"].items():
            assert len(rs)==10
            for method in ("equality","inequality","logistic"):
                ms=[r["methods"][method] for r in rs]
                for alpha in ("None","0.001","0.01","0.05"):
                    label=f"{view}/{arm}/{method}/{alpha}"
                    if any("failed" in m for m in ms):
                        out.setdefault(label,[]).append(dict(seed=seed,failures=[r["class_id"] for m,r in zip(ms,rs) if "failed" in m]))
                        continue
                    levels=[m["levels"][alpha] for m in ms]
                    new_n=sum(m["new_n"] for m in ms);old_n=sum(m["old_n"] for m in ms)
                    assert new_n==3498 and old_n==9*new_n
                    for l,m in zip(levels,ms):
                        if alpha!="None":assert l["calib_flips"] <= float(alpha)*(m["cal_n"]+1)+1.e-10
                    fields={k:sum(l[k] for l in levels) for k in ("support","novel","old_flips","old_correct","calib_flips")}
                    out.setdefault(label,[]).append(dict(seed=seed,new_n=new_n,old_n=old_n,cal_n=sum(m["cal_n"] for m in ms),
                           fit_s=sum(m["fit_seconds"] for m in ms),parent_s=sum(r["parents_seconds"] for r in rs),
                           score_calibrate_s=sum(m["score_calibrate_seconds"] for m in ms),
                           **fields))
    return dict(per_seed=out,clock=clocks)

def main():
    p=argparse.ArgumentParser();p.add_argument("--raw",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    r=summarize(a.raw)
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/"summary.json").write_text(json.dumps(r,indent=1)+"\n")
    with zipfile.ZipFile(a.output/"per_class.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for path in sorted(a.raw.glob("*.json")):z.write(path,arcname=path.name)
    for view in ("path","raster","combined"):
        print(view)
        for arm in ("physical","price_off","passive","lif","raw"):
            row=[]
            for method in ("equality","inequality","logistic"):
                ls=r["per_seed"][f"{view}/{arm}/{method}/0.01"]
                if any('failures'in l for l in ls):row.append("failure");continue
                row.append((round(100*mean(x["novel"]/x["new_n"] for x in ls),2),
                          round(100*mean(x["old_flips"]/x["old_n"] for x in ls),2),
                          round(mean(x["support"] for x in ls),1),round(1000*median(x["fit_s"]/10 for x in ls),2)))
            print(arm,row)
    print("failed variants",sum(any("failures"in a for a in ls) for ls in r["per_seed"].values()))

if __name__=="__main__":main()

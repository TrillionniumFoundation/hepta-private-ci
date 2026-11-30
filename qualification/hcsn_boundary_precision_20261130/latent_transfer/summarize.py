"""Archive deduplicated fitted states with per-process records and training-index checks."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile
from statistics import mean, median

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--raw",type=Path,required=True)
    parser.add_argument("--grid",type=Path,required=True);parser.add_argument("--out",type=Path,required=True)
    a=parser.parse_args()
    all_clocks=json.loads((a.raw/"processes.json").read_text());results={}; aliases={}
    arms=["direct","hard","random_online","supervised_online","random_adam","supervised_adam","attention","wb"]
    for arm in arms:
        rows=[json.loads((a.raw/f"{arm}-{s}.json").read_text()) for s in (17,41,73)]
        clocks=[next(v["cold_s"] for v in all_clocks if v["seed"]==r["seed"] and v["arm"]==arm) for r in rows]
        results[arm]=dict(selected=[r["selected_test"] for r in rows],final=[r["final_test"] for r in rows],
                  epochs=[r["first_best_epoch"] for r in rows],mean_selected=mean(r["selected_test"] for r in rows),
                  median_cold_s=median(clocks),median_optimizer_s=median(r["fit_s"] for r in rows),
                  median_preparation_s=median(r["init_engineering_s"] for r in rows),
                  gates=[r["gates"] for r in rows])
    for s in (17,41,73):
        ds=[json.loads((a.raw/f"{f}-{s}.json").read_text()) for f in ("random_online","supervised_online","random_adam","supervised_adam","attention")]
        for k in ["training_index_sha256","validation_index_sha256","shuffle_digest"]:
            assert len(set(x[k] for x in ds))==1
    with zipfile.ZipFile(a.out/"states.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as zi:
        with zipfile.ZipFile(a.out/"count_state.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as zb:
            seen={}
            for p in sorted(a.raw.glob("*.npz")):
                h=hashlib.sha256(p.read_bytes()).hexdigest()
                if h not in seen:
                    seen[h]=p.name
                    if p.name.startswith("wb-"):zb.write(p,p.name)
                    else:zi.write(p,p.name)
                aliases[p.name]=dict(file=seen[h],sha256=h,archive="count_state.zip" if p.name.startswith("wb-") else "states.zip")
    grid={}
    for p in sorted(a.grid.glob("*.json")):
        v=json.loads(p.read_text());ref=json.loads((a.raw/f"supervised_{v['arm']}-{v['seed']}.json").read_text())
        gap=max(abs(k['validation']-t) for k,t in zip(ref['phases'],v['dev_trajectory']))
        assert gap<1e-10
        grid[p.stem]=v
    with zipfile.ZipFile(a.out/"receipts.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in sorted(a.raw.glob("*.json")):z.write(p,"primary/"+p.name)
        for p in sorted(a.grid.glob("*.json")):z.write(p,"clock_grid/"+p.name)
        z.writestr("weight_aliases.json",json.dumps(aliases,indent=1))
    (a.out/"summary.json").write_text(json.dumps(dict(primary=results,secondary=grid,aliases=aliases),indent=1)+"\n")

if __name__=="__main__":main()

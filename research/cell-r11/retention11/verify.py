"""Fast aggregate verification using the archived R10 reference and this audit bundle."""
import csv,json,os
from pathlib import Path
from collections import Counter

ROOT=Path(os.environ.get("CELL_R10",Path(__file__).resolve().parents[2]/"cell-r10"))

def rows(path):
    with open(path) as f:
        return list(csv.DictReader(f))
def data(name):
    return json.loads(Path(name).read_text())

def check():
    T=rows("eight.csv")
    old=[row for row in rows(ROOT/"capped/retrieval_trials.csv")if row["plan"]=="nearest_partial1"]
    assert len(T)==len(old)==8
    for a,b in zip(T,old,strict=True):
        assert all(a[key]==b[key] for key in ("record","denied","missed","meets"))
    assert sum(int(row["all_itemwise_pass"])for row in T)==3
    assert sum(int(row["active_first_meets"])for row in T)==8
    classes=rows("classes.csv")
    assert len(classes)==3000
    ref=rows(ROOT/"capped/retrieval_classes.csv")
    assert len(ref)==150
    for r in rows("hinges.csv"):
        detail=[c for c in classes if c["plan"]==r["plan"] and c["record"]==r["record"]]
        assert len(set(x["label"]for x in detail))==len(detail)==150
        assert all(int(c["denied"])==int(c["automatic"])+int(c["reviewed"])<=int(c["cap"]) and
                   int(c["z_auto"])<=int(c["cap"]) for c in detail)
        assert sum(int(c["denied"])for c in detail)==int(r["denied"])
        assert sum(c["denied"]==c["cap"] for c in detail)==int(r["tight"])
        assert int(r["total_hinges"])==int(r["unknown_hinges"])+int(r["old_hinges"])
        assert int(r["unknown_flip_cost"])==249-int(r["missed"])
        if r["plan"]=="nearest_partial1":
            mapping={s["label"]:s for s in ref}
            for c in detail:
                assert all(c["denied"]==mapping[c["label"]]["nearest_partial1_"+r["record"]+"_active"+k]for k in "12")
    for filename,expect in [("grid.csv",200),("mixtures.csv",1085),("rank_search.csv",data("rank_search.json")["unique"]),("support.csv",891)]:
        trial=rows(filename)
        assert len(trial)==expect
        valid=[x for x in trial if x["variants"]==x["pass_count"]]
        if filename!="grid.csv":
            ans=data(filename.replace(".csv",".json"))
            best=min(valid,key=lambda x:(int(x["worst_single"]),int(x["worst_missed"]),int(x["worst_denied"]),int(x["auto_out"])+int(x["auto_in"])))
            assert best=={k:str(v)for k,v in ans["best"].items()}
    print("PASS: 8 historic pairs, 3,000 class rows, 20 perturbation rows, four candidate families")
if __name__=="__main__":check()

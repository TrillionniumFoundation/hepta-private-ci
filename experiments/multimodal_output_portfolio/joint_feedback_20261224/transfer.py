"""Read one complete factorial export. Keep a separate, strict cross-backend gate."""
import argparse
import io
import json
from pathlib import Path
import zipfile

from analyze import EVAL, TRAIN, study
from saved import check, old_trees, new_trees
from prepare import AFTER, BEFORE, bound


def evaluate(folder, bank, old, selected, binary, edit=None):
    index = json.loads((folder/"index.json").read_bytes())
    raw = bytearray()
    check(len(index["parts"]) == 20 and index["members"] == 130, "completeness")
    for i,p in enumerate(index["parts"]):
        check(p["name"] == f"panel.part{i:02d}", "part order")
        data = bound((folder/p["name"]).read_bytes(), p["sha256"])
        check(len(data) == p["bytes"],"part size")
        raw.extend(data)
    path = folder/"panel.zip"
    if not path.exists():
        with path.open("xb") as f:
            f.write(raw)
    check(raw == path.read_bytes() and len(raw) == index["archive"]["bytes"], "transport")
    with zipfile.ZipFile(io.BytesIO(bound(raw,index["archive"]["sha256"]))) as z:
        check(z.testzip() is None and len(set(z.namelist()))==len(z.namelist())==130,"crc")
        run = json.loads(z.read("run.json"))
        check(run["participant_counts"]==[8,8] and run["trees"] == 64 and
              run["arms"]["00"]["checkpoint"] == BEFORE and run["arms"]["11"]["checkpoint"] == AFTER,
              "participants and checkpoints")
        for v in run["arms"].values():
            v["total_forward_seconds"] = sum(v.pop("seconds"))
    arms = {a:{} for a in ("00","01","10","11")}
    for a,i,t in new_trees(bank,path,index):
        check(i not in arms[a], "duplicate")
        arms[a][i] = t
    for g in "01":
        for i in range(16):
            check(all(r["cache"] == s["cache"] and r["gross"] == s["gross"]
                      for r,s in zip(arms[g+"0"][i],arms[g+"1"][i],strict=True)), "payload identity")
    drift = {a:dict(total=0, changed_cache=0, changed_probability=0, max_abs_gross=0.,
                    changed_quality=[0]*4) for a in ("00","11")}
    for a,i,t in old_trees(bank,old,selected):
        row = drift[a]
        for r,s in zip(t,arms[a][i],strict=True):
            row["total"] += 1
            row["changed_cache"] += int(r["cache"] != s["cache"])
            row["changed_probability"] += int(r["mass"] != s["mass"])
            row["max_abs_gross"] = max(row["max_abs_gross"],float(abs(r["gross"][i]-s["gross"][i])))
            for k in range(4):
                row["changed_quality"][k] += int(r["q"][k] != s["q"][k])
    result = dict(run=run, archive=index["archive"], cross_backend=drift,
                  byte_parity=all(d["changed_cache"] == 0 for d in drift.values()),
                  train=study(arms,TRAIN,binary),evaluation=study(arms,EVAL,binary))
    if edit:
        from compare import read
        _,edited,controls = read(bank,selected,edit)
        for i in range(16):
            for j,r in enumerate(arms["11"][i]):
                check(edited[i][j]["cache"] == r["cache"] and
                      controls[i][j] == r["mass"]/1024, "paired counterfactual")
        result["direct_edit_same_backend"] = dict(cache_matches=16*73,probability_matches=16*73)
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("folder","bank","old","selected","binary","destination"):
        ap.add_argument(k,type=Path)
    ap.add_argument("--edit",type=Path)
    a = ap.parse_args()
    answer = evaluate(a.folder,a.bank,a.old,a.selected,a.binary.resolve(),a.edit)
    with a.destination.open("x") as f:
        print(json.dumps(answer,indent=2,sort_keys=True,allow_nan=False),file=f)

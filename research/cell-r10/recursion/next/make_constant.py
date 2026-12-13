"""Export anonymous historical count tuples, audit payoffs and action choices only."""
from assess import *
import zlib
import base64


def packed(row, cluster=0):
    return [cluster,int(row["n_audit"]),*(int(row["a"+str(j)])for j in ACTIONS)]


def export():
    old = [packed(r) for file in ["history.csv.gz","holdout.csv.gz"] for r in read(HERE.parent/file)]
    data = read(HERE/"held.csv.gz")
    _,gate,_,n = read_panel()
    shrink = decisions(history()[:3],(gate,n))["shrink"]
    chosen = read(HERE/"actions.csv.gz")
    panels = {}
    for label in ("time","sim"):
        ix = [i for i,row in enumerate(data) if row["panel"]==label]
        groups = sorted(set(data[i]["cluster"]for i in ix))
        rows = [packed(data[i],groups.index(data[i]["cluster"]))+[int(shrink[i])]for i in ix]
        options = [[[int(r[str(i)])for i in ix]for r in chosen if int(r["gen"])==g]for g in LAST]
        panels[label] = [rows,options]
    payload = json.dumps([list(ACTIONS),old,panels],separators=(",",":")).encode("ascii")
    source = (HERE/"constant.template").read_text()
    code = source.replace("__BLOB__",base64.b64encode(zlib.compress(payload,9)).decode("ascii"))
    (HERE/"constant_cloud.py").write_text(code)


if __name__=="__main__":
    export()

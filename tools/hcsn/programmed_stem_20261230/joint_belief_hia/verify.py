"""Audit public aggregates and the *only* pre/post amendments. No cache or native compiler needed."""
from pathlib import Path
import sys,json,hashlib,statistics
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from proof import budget
def need(ok):
    if not ok:raise ValueError("aggregate")
def read(k):return json.loads((D/(k+".json")).read_bytes())
def sha(s):return hashlib.sha256(s).hexdigest()
def locks():
    for name in ["FROZEN.sha256","REVIEW.sha256"]:
        for row in (D/name).read_text().splitlines():
            pin,k=row.split("  ")
            need(Path(k).name==k and sha((D/k).read_bytes())==pin)
    first=read("FIRST")
    need(sha(first["source"].encode())==first["pin"]=="7d6ce17c01a953acd90d5ba808850b9b2bb9932338b238914001844d2be9891b")
    need(first["exit"]==1)
    for row in first["source"].splitlines():
        pin,k=row.split("  ")
        text=(D/k).read_text()
        if k in first["changes"]:
            old,new=first["changes"][k]
            need(text.count(new)==1)
            text=text.replace(new,old)
        need(sha(text.encode())==pin)
def audit():
    locks()
    r=read("RESULTS")
    import base64
    need(sha((D/"bank28.hia").read_bytes())==r["compiled"]["28"]["source"])
    need(sha(base64.b64decode((D/"BANK.base64").read_bytes().strip(),validate=True))==r["payload"])
    t=read("TIMES")
    need(len(r["rows"])==len(t["rows"])==6)
    totals={"10":[0,0,0],"28":[0,0,0]}
    for j,(z,time) in enumerate(zip(r["rows"],t["rows"])):
        n=z["horizon"]
        need(n==[64,64,64,128,64,96][j] and z["rows"]==16384 and time["rows"]==1024)
        for key in totals:
            v=z["cases"][key]
            spec=budget(int(key),n)
            need(v["proof"]==spec and z["joint_error"]<spec["observer_bound"])
            a,b=v["raw"],v["protected"]
            need(a["maximum"]<spec["real_bound"]<spec["upper"])
            need(0<=a["disagree"]<=v["redirect"]<=z["rows"] and not b["disagree"])
            need(0<=time["redirect"][key]<=1024)
            if a["disagree"]:
                need(a["max_mismatched_margin"]<=spec["upper"])
                ex=a["first"]
                need((ex["score"]>0)!=(ex["reference"]>0) and abs(ex["score"])<=spec["upper"])
            for i,x in enumerate((a["disagree"],v["redirect"],b["disagree"])):totals[key][i]+=x
        for k,arr in time["ns"].items():
            need(len(arr)==7 and min(arr)>0 and round(statistics.median(arr)/1024/1e3,3)==time["median_per_row_us"][k])
    for k,a in t["mean_medians_us"].items():
        need(round(sum(statistics.median(o["ns"][k]) for o in t["rows"])/6144/1e3,3)==a)
    print(totals)
if __name__=="__main__":audit()

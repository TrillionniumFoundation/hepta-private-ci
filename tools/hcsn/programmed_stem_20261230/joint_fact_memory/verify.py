"""Run deterministic byte-level controls and audit the public aggregates. No raw examples required."""
import sys,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from cells import load,certify,Cells
from data import need,sha,D,json
from augment import patch
from asm import program

def read(name):return json.loads((D/(name+".json")).read_bytes())
def verify():
    for name in ("FROZEN.sha256","REVIEW.sha256"):
        for row in (D/name).read_text().splitlines():
            sig,k=row.split("  ")
            need(Path(k).name==k and sha((D/k).read_bytes())==sig)
    w=load()
    need(certify(w)==read("WEIGHT")["cert"])
    r=read("RESULTS");a=read("AUDIT");d=read("SEALED");e=read("EXTRA")
    need(d["freeze"]==sha((D/"FROZEN.sha256").read_bytes()))
    need(d["compiler"]["source"]==sha(program().encode()))
    need(e["compiler"]["source"]==sha(patch().encode()))
    for i in range(1,4):
        left="en_"+str(i);right="en-10k_"+str(i)
        need(d["sources"][left]==d["sources"][right])
        need(r[right]["fresh"]["n"]==0)
        for view in ("all","beyond8"):
            need(r[left][view]==r[right][view])
        hist=a["required_depth"][left]
        for k in (1,2,4,8):
            arm="hia" if k==8 else "depth"+str(k)
            need(sum(v for n,v in hist.items() if int(n)<=k)==r[left]["all"]["arms"][arm][0])
    for f in ("all","fresh","beyond8"):
        for m in d["arms"]:
            for i in range(3):
                need(r["en"][f]["arms"][m][i]==sum(r["en_"+str(t)][f]["arms"][m][i] for t in (1,2,3)))
            need(sum(r["en"][f]["arms"][m])==r["en"][f]["n"])
    all_results=r["en"]["all"]
    need(all_results["arms"]["hia"]==all_results["arms"]["attention"]==[3000,0,0])
    need(all_results["arms"]["attention8"]==[2165,0,835])
    need(a["conditional"]["absent"]+a["conditional"]["visible_rejected"]==835)
    need(a["prefixes"]["unique"]==r["en"]["fresh"]["n"]==2635)
    need(e["grid"]["totals"]==dict(cases=7*6*5*49,old_ok=7*6*5*7,new_ok=7*6*5*49))
    for x in (2,3):
        c=Cells(w)
        commands=[(1,1,v) for v in range(1,7)]+[(1,2,x),(2,2,5),(1,2,6)]
        commands+=[(1,2,4-i%2) for i in range(24)]
        for ev in commands:need(c.apply(ev)==0)
        need(sha(c.dump())==e["pair"]["state"] and c.apply((4,5,6))==0)
        c.rollback(0);need(not any(c.dump()))
    for t in (read("TIMES")["en"],read("KERNEL_TIMES")):
        need(t["commands"]==24108 and t["stories"]==600)
        for k,v in t["ns"].items():
            need(min(v)>0 and len(v)==7)
            if "median_ns_per_command" in t:
                need(t["median_ns_per_command"][k]==round(statistics.median(v)/24108,2))
    print("aggregate and collision checks passed")
if __name__=="__main__":verify()

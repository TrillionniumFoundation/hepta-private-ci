"""Compare both policies on disk and tmpfs and release only aggregate facts."""
from pathlib import Path
import os
import json
from owner_audit import audit,read,sha,check
from owner_overlay import PIN


def run():
    home=Path(os.environ["OWNER_HOME"])
    base=read(home/"trials.json")[2:]
    cover=read(home/"covered83.json")
    disk=read(home/"disk83.json")
    ref=read(home/"tensor-reference.json")
    summary=audit(base,ref)
    published=read("owner-learn.json")
    check(all(summary[k]==published[k]for k in summary),"original run")
    second=audit(cover,ref,True)
    same=audit(disk[:2],ref)
    other=audit(disk[2:],ref,True)
    for x,y,z in zip(base,cover,second["cases"],strict=True):
        check(x["events"][:5]==y["events"][:5]and all(x[k]==y[k] for k in ("fit2","fit5","decision1")),
              "common history")
        v=z["phases"][1]
        check(y["offer"]==[v[k]for k in ("parent","fit","proposed")],"recorded proposal")
        check(v["parent"]!=v["proposed"] and x["events"][6]==y["events"][6],"same B2 incumbent")
    for x,y in zip(base+cover,disk,strict=True):
        check(x.keys()==y.keys() and all(x[k]==y[k] for k in x if k not in ("seconds","log")),"storage")
    for m,n in ((summary,same),(second,other)):
        check(all(m[k]==n[k] for k in m if k!="cases"),"same outcomes")
    def payments(x):
        bills=[v[1][2] for row in x for v in row["events"] if v[1][1]=="read"]
        return dict(orders=96*len(bills),debits=96*sum(bills))
    files=("owner-learn.json","request-native.json","COVER_ACTIONS.md","coverage_overlay.py","coverage_audit.py")
    output=dict(commit=PIN,storage="tmpfs",reference="owner-learn.json",retrospective=True,
        sources={k:sha(k)for k in files},decode_outside_table=True,matched_events=10,matched_fits=4,
        original=payments(base),alternative=payments(cover),disk_base=same["cases"],disk_cover=other["cases"],
        inputs={k:sha(home/k) for k in ("trials.json","tensor-reference.json","covered83.json","disk83.json")},
        target=read(home/"cover-map83.json"),**second)
    with open("coverage-learn.json","x")as f:
        json.dump(output,f,sort_keys=True,indent=2,allow_nan=False)
        f.write("\n")
    print({k:v for k,v in second.items() if k!="cases"},payments(base),payments(cover))


if __name__=="__main__":
    run()

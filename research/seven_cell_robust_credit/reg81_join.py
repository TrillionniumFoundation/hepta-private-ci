"""Post-review matching to the 2025 Multimodal test frame. Never change the locked primary verdict."""
import json
from pathlib import Path
import sys
from lineage_source import check,digest,wire
from reg80_fetch import inventory,verify
from reg80_labels import bit,read

ROOT=Path(__file__).resolve().parent


def reconcile(folder):
    primary=read(folder)
    check(wire(primary)==(ROOT/"reg80_labels.json").read_bytes())
    old,other,dev=json.loads((ROOT/"reg81_history.json").read_bytes())
    check(old==other and len(old)==len(set(old))==510 and len(set(dev))==100)
    data=inventory()
    new=data["multimodal"]["ids"]
    check(set(new)<set(old) and not set(old).intersection(dev))
    reports={}
    for name,meta in data.items():
        rows=primary["records"][name]
        log=[]
        full=set(meta["ids"])
        for i,(path,h,n) in enumerate(meta["submissions"]):
            b=(folder/h).read_bytes()
            check(rows[i]["content"]==verify(b,h,n))
            v=json.loads(b)
            row=rows[i]
            if name=="multilingual":
                ids=full.intersection(v)
                check(all(bit(v[k]["resolved"]) for k in ids))
                at_least=sum(int(v[k]["resolved"]) for k in ids)
                log.append(dict(i=i,overlap=len(ids),foreign=sorted(set(v)-full),
                                low=at_least,high=at_least+len(full-ids)))
            elif row["status"]=="count_only":
                k=row["reported"]
                log.append(dict(i=i,k=k,low=max(0,k-30),high=min(480,k)))
            else:
                yes=v["resolved"]
                check(len(yes)==len(set(yes)) and set(yes)<=set(old))
                removed=set(yes)-full
                current=full.intersection(yes)
                bits="".join(str(int(k in current)) for k in new)
                log.append(dict(i=i,k=len(yes),removed=sorted(removed),
                                low=len(current),high=len(current)))
                row.update(status="complete",bits=bits)
        reports[name]=log
    return dict(reports=reports,subset=primary,prior=digest(old),discarded=sorted(set(old)-set(new)))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(reconcile(Path(sys.argv[1]))))

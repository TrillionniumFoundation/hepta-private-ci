"""Review three per-process CPU logs. Warm-up is retained but excluded from comparisons."""
import json
import sys
from hashlib import sha256
from pathlib import Path
from statistics import median

HERE=Path(__file__).resolve().parent
MEASURES=["prepare","install","witness","agent","evidence","frontier","observer","close","drop","inside"]
LIMIT=1025000000


def check(x):
    if not x:
        raise ValueError("meter")


def read(entry):
    raw=(HERE/entry["name"]).read_bytes()
    check(sha256(raw).hexdigest()==entry["hash"])
    return raw


def parse(data,batch):
    rows=data.decode("ascii").splitlines()
    check(len(rows)==36)
    records=[]
    for pos,row in enumerate(rows):
        sample,mode,tail=row.split(" ",2)
        trial=pos//4
        order=list(range(4))
        if trial:
            j=(trial-1)%4
            order=order[j:]+order[:j]
            if trial>4:
                order=order[::-1]
        m=order[pos%4]
        check(sample==str(trial) and mode==str(m))
        if batch:
            total,tail=tail.split(" ",1)
        array=json.loads(tail)
        check(len(array)==10 and all(type(x) is int and 0<=x for x in array))
        check(sum(array[:-1])<=array[-1])
        total=int(total) if batch else array[-1]
        check(total>=array[-1])
        records.append(dict(trial=trial,mode=m,total=total,row=array))
    return records


def summarize(records):
    def mode(k):
        return [z for z in records if z["mode"]==k and z["trial"]>0]
    groups={}
    for i in range(4):
        items=mode(i)
        check([a["trial"] for a in items]==list(range(1,9)))
        totals=[e["total"] for e in items]
        pairs=[x["total"]-y["total"] for x,y in zip(mode(0),items,strict=True)]
        vs_one=[x["total"]-y["total"] for x,y in zip(mode(1),items,strict=True)]
        costs={k:sum(x["row"][j] for x in items) for j,k in enumerate(MEASURES)}
        costs["shared_and_loop"]=sum(totals)-costs["inside"]
        groups[i]=dict(n=len(items),min=min(totals),max=max(totals),twice_median=int(2*median(totals)),
                       sum=sum(totals),by_step_sum=costs,
                       savings_against_0=pairs,savings_against_1=vs_one)
    return groups


def main():
    cfg=json.loads((HERE/"fixture_meter_runs.json").read_bytes())
    group={}
    for k in "ABC":
        rec=cfg["runs"][k]
        read(rec["code"])
        group[k]=summarize(parse(read(rec["data"]),k=="C"))
    read(cfg["builder"])
    check(group["A"][0]["n"]==8)
    before,after=group["C"][0],group["C"][1]
    saved=before["sum"]-after["sum"]
    return dict(units="process CPU ns",runs=group,limit=LIMIT,paired_ns=saved,
                unchanged_work_mean_remaining_numerator=8*LIMIT-after["sum"],
                mean_denominator=8)


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,separators=(",",":")))

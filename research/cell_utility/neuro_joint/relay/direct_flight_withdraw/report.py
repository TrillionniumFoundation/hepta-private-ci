"""Endpoint rows, alternatives and concentration statistics."""
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent


def pool(variants,fields,key,mode):
    matrix = [v[key][mode] for v in variants]
    return [dict(zip(fields,map(sum,zip(*series,strict=True)),strict=True))
            for series in zip(*matrix,strict=True)]


def summary(values,rows,fields,key,mode):
    old = [row[key]["counts"] for row in rows]
    total = list(map(sum,zip(*old,strict=True)))
    table = pool(values,fields,key,mode)
    cases = [[dict(zip(fields,record,strict=True)) for record in v[key][mode]] for v in values]
    def worst(metric,base,observed):
        subset = [(min(r[metric] for r in group),i,old[i][base])
                  for i,group in enumerate(cases) if old[i][base]>0]
        retained = min(subset,key=lambda a:a[0]/a[2]) if subset else None
        return dict(minimum=retained,sites=sum(all(r[metric]>0 for r in group)
                                               for group in cases),base=total[base],
                    aggregate=min((r[metric],i) for i,r in enumerate(table)),
                    examples=sum(observed(r) for g in cases for r in g))
    return dict(table=table,hit=worst("hit",0,lambda r:r["lost"]!=r["awards"]),
                net=worst("net",11,lambda r:r["other_lost"]>0),
                exposure=sum(r["awards"] for r in table),
                squares=sum(r["awards"]**2 for r in table),
                no_gain=sum(r["gained"]==0 for group in cases for r in group),
                losses=sum(r["lost"]>0 for group in cases for r in group),
                conserved=sum(r["saved"]>0 for group in cases for r in group))


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    baseline = json.loads((HERE/"../direct_flight_mesh/results.json").read_bytes())
    for role in ("original","exchanged"):
        observed = data[role]["observed"]
        old = baseline[role]["observed"]["panels"]
        for key in observed["panels"][0]:
            for mode in observed["panels"][0][key]:
                for start,stop in ((0,1),(1,17)):
                    values = summary(observed["panels"][start:stop],old[start:stop],observed["fields"],key,mode)
                    table = values.pop("table")
                    print(role,key,mode,start,values)
                    for i,r in enumerate(table):
                        print(i,[r[k] for k in observed["fields"]])


if __name__=="__main__":
    report()

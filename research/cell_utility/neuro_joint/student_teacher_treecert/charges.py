"""Standalone arithmetic over the wire ledger. Does not import the replay or require any datasets."""
from fractions import Fraction as F
import json
from pathlib import Path

HERE=Path(__file__).parent
COUNTS=dict(base=3,withdraw=216,swap=432)
PATHS={1:"residual",2:"reverse",3:"full",4:"cache"}
HEADER=15
PUBLIC=24


def check(value):
    if not value:
        raise ValueError("inconsistent receipt")


def validate(record):
    inputs=record["inputs"]
    bill=record["traffic"]
    check(inputs["events"]==sum(COUNTS.values()) and record["checked"]==2606)
    check(inputs["model_bytes"]==651*639 and inputs["manifest_bytes"]==72)
    check(record["header"]==HEADER and record["levels"]==28)
    check(record["workers"]==PUBLIC and bill["readiness"]==PUBLIC and bill["fixture"]==216*3+1851*86)
    check(record["cache_bytes_per_base"]==record["system_payload"]==7480)
    check(record["residual_payload"]==1020 and record["levels_of_tree"]==4)
    check([record["disruptions"][str(j)]["status"] for j in range(5,9)]
          ==["partial","ok","stale","ok"])
    table=bill["traffic"]
    keys={f"{tag}/{kind}" for tag in PATHS for kind in COUNTS}
    check(set(table)==keys|{"0/base"}|{f"{tag}/swap" for tag in range(5,9)})
    check(table["0/base"]["tx"]==PUBLIC*HEADER and table["0/base"]["frames"]==PUBLIC)
    for key,row in table.items():
        op,kind=key.split("/")
        code=int(op)
        if code==0:
            continue
        n=1 if code>4 else COUNTS[kind]
        frames=row["up"]["frames"]
        check(frames==row["down"]["frames"] and row["frames"]==2*frames)
        if code==4 and kind!="base":
            check(n<=frames<=4*n and frames%3==0)
        else:
            check(frames==PUBLIC*n)
        check(row["edges"]==PUBLIC)
        size=1020 if code not in (3,4) else 7480
        check(row["up"]["raw"]==frames*size)
        check(row["down"]["raw"]==frames*(639 if size==1020 else 0))
        for direction in ("up","down"):
            values=row[direction]
            check(values["payload"]<=values["raw"])
            check(values["total"]==frames*HEADER+values["payload"])
        check(row["tx"]==row["up"]["total"]+row["down"]["total"])
    for kind in COUNTS:
        check(table[f"1/{kind}"]==table[f"2/{kind}"])
    check(table["3/base"]==table["4/base"])
    check(table["4/swap"]["frames"]==2*table["4/withdraw"]["frames"])


def amount(rows):
    def total(field):
        return sum(row[field] for row in rows)
    def subtotal(field,direction):
        return sum(row[direction][field] for row in rows)
    return dict(bytes=total("tx"),frames=total("frames"),up=subtotal("total","up"),
                down=subtotal("total","down"),raw=subtotal("raw","up")+subtotal("raw","down"),
                max_frame=max(row[side]["max_frame"] for row in rows for side in ("up","down")))


def run(record):
    validate(record)
    t=record["traffic"]["traffic"]
    groups={}
    for op,name in PATHS.items():
        rows=[t[f"{op}/{kind}"] for kind in COUNTS]
        groups[name]=dict(all=amount(rows),edits=amount(rows[1:]),
                          **{kind:amount([t[f"{op}/{kind}"]]) for kind in COUNTS})
    fault=amount([t[f"{j}/swap"] for j in range(5,9)])
    fixed=dict(boot=record["traffic"]["fixture"]+PUBLIC,finish=t["0/base"]["tx"],
               candidate=record["inputs"]["model_bytes"],route=record["inputs"]["manifest_bytes"])
    projections={}
    for key in ("base","withdraw","swap","edits","all"):
        numerator=groups["full"][key]["bytes"]
        denominator=groups["residual"][key]["bytes"]
        projections[key]=dict(cold_cost_over_residual=str(F(numerator,denominator)),
                    first_k_not_cheaper=(numerator+denominator-1)//denominator)
    return dict(groups=groups,faults=fault,fixed=fixed,reuse_at_same_totals=projections)


if __name__=="__main__":
    print(json.dumps(run(json.loads((HERE/"results.json").read_bytes())),indent=2,sort_keys=True))

"""Recompute fixed-information contrasts, conditional opportunities and paid bytes."""
from collections import Counter
import json
from pathlib import Path

from stream_owner import require


def add(rows):
    result = Counter()
    for row in rows:
        result.update(row)
    return result


def charge(row):
    return row["sent"]+row["received"]


def measured(row):
    c = row["wire"]["host"]
    return dict(requests=c["requests"], bytes=c["search_sent"]+c["search_received"],
                activate=c["activate_sent"]+c["activate_received"],
                close=c["close_sent"]+c["close_received"],
                host_ns=row["service_ns"],host_cpu_ns=row["cpu_ns"],
                schedule_cpu_ns=row["wire"]["service"]["cpu_ns"])


def native(work):
    return sum(v for row in work.values() for k,v in row.items() if k.endswith(("_in","_out")))


def fold(record):
    training,client = record["training"], record["service"]
    ms = client["results"]
    a,f = training["actions"],training["fixed"]
    require(a == client["choice"],"real advice")
    pairs = client["audit"]["opportunities"]
    costs = {k:measured(v) for k,v in ms.items()}
    for name,entry in ms.items():
        m = entry["tasks"]
        calls = costs[name]["requests"]
        require(calls == 3*m["tasks"]-m["first"]-m["early"],"call identity")
        require(m["tasks"] == m["found"]+m["no_match"],"answer count")
        require(client["audit"]["checked"][name]["valid"] == m["tasks"],"failed inspection")
    best = min(("SS","DD"),key=lambda k:costs[k]["requests"])
    all_best = min(("SS","DD","DS","SD"),key=lambda k:costs[k]["requests"])
    labels = dict(fixed=f, learned=a, swapped=a[::-1], hand="DS", opposite="SD", counter=a,
                  oracle_fixed=best,oracle_table=all_best, student="student", withdrawal="withdraw")
    labels.update(SS="SS",DD="DD")
    stats = {}
    for label,key in labels.items():
        row = ms[key]["tasks"]
        stats[label] = dict(costs[key],early=row["early"],found=row["found"],no_match=row["no_match"])
    for key in ("requests","bytes","found","early","no_match"):
        require(stats["student"][key] == stats["learned"][key],"readout not applied")
        require(stats["withdrawal"][key] == stats["SS"][key],"fallback")
    correction = Counter()
    for pattern,n in pairs.items():
        if pattern == "first":
            continue
        g = "EP".index(pattern[0])
        old,new = f[g] in pattern[1:],a[g] in pattern[1:]
        correction.update(improved=n*int(new and not old),lost=n*int(old and not new))
    require(correction["improved"]-correction["lost"] ==
            stats["fixed"]["requests"]-stats["student"]["requests"],"paired identity")
    train = measured(training)
    cost = dict(teaching=train["bytes"],training_activation=train["activate"],transfer=record["reader_pipe"]["sent"],
                response=record["reader_pipe"]["received"],writer=native(training["profile"]),
                reader=native(client["startup"]["work"]),audit=charge(client["audit_wire"]),
                teaching_audit=charge(record["training_check"]),training_ns=training["whole_ns"],
                training_cpu_ns=training["whole_cpu_ns"],load_ns=client["startup"]["ns"])
    return dict(source=record["source"],learned=a,fixed=f,oracle_fixed=best,oracle_table=all_best,
                costs=cost,stats=stats,paired=correction)


def summary(data):
    require(data["sdk"]=="0.28.0","SDK")
    parts = [fold(record) for record in data["folds"]]
    stats = {k:add(p["stats"][k] for p in parts) for k in parts[0]["stats"]}
    costs = add(p["costs"] for p in parts)
    gain = stats["fixed"]["bytes"]-stats["student"]["bytes"]
    delta = stats["fixed"]["requests"]-stats["student"]["requests"]
    if delta:
        require(gain % delta == 0, "fixed request size")
    def price(fee):
        return dict(net=gain-fee, break_even=fee//gain+1 if gain>0 else None)
    return dict(folds=parts,stats=stats,fees=costs,paired=add(p["paired"] for p in parts),
                requests_saved=delta,search_bytes_saved=gain,
                service_only=price(costs["transfer"]),
                both_readers=price(costs["transfer"]+costs["reader"]),
                full_training=price(costs["transfer"]+costs["reader"]+costs["writer"]+
                                    costs["teaching"]+costs["training_activation"]),
                compact_5byte_net=5*delta-costs["transfer"])


if __name__ == "__main__":
    print(json.dumps(summary(json.loads((Path(__file__).parent/"results.json").read_text())),
                     sort_keys=True,indent=2))

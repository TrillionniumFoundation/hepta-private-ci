"""Independent checks on the third-party summaries and their counted subsets."""
from collections import Counter
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

from scan88 import HERE,check,read,source,scan,fold


def prices(parts,total):
    check(sum(v["count"] for v in parts)==total["panels"]==640)
    check(not total["production"] and not total["payment"] and total["fee"]==250)
    out = {}
    for cond,record in total["totals"].items():
        base = record["dense"]
        rows = []
        for name in ("dense","bound","middle"):
            merged = Counter()
            for p in parts:
                merged.update(p["data"][cond][name])
            row = record[name]
            check(all(row[k]==v for k,v in merged.items()))
            check(row["price"]==100*row["audits"]+row["proxy"]+25000*row["rounds"])
            delta = row["price"]-base["price"]
            check(row["extra_cents"]==delta)
            saved = base["rounds"]-row["rounds"]
            if saved:
                check(Q(row["break_even_fee"])==250+Q(delta,100*saved))
            else:
                check(row["break_even_fee"] is None)
            rows.append([str(Q(row["price"],64000)),row["bad"],row["less"],row["more"]])
        out[cond] = rows
    return out


def ticket(scores,diagnosis):
    check(not scores["gate"]["passed"] and not scores["production"] and not scores["payment"])
    for label,row in diagnosis.items():
        check(row["predicted"]["complete"]==row["true_history"]["complete"])
        check(row["true_history"]["rows"]==scores["primary"]==4700)
        for field,value in row["true_history"].items():
            check(sum(p[field] for p in row["by_source"])==value)
        if label.endswith(("_bp","_direct")):
            check(row["true_history"]==scores["models"]["all_16_"+label]["primary"])
            check(row["blank"]==scores["models"]["mask_all_16_"+label]["primary"])
    return [[scores["models"][f"all_16_{seed}_linear"]["primary"]["complete"],
             *[diagnosis[f"{seed}_{m}"]["true_history"]["complete"]
               for m in ("direct","bp","readout")]] for seed in (41,83,127)]


def moments(joint,route):
    stats = {}
    for v in route:
        width = 2**(v["depth"]-1)
        check(v["order"]==width and Q(v["parity_gap"])==Q(1,2**(width-1)))
        check(sum(v["rank_increments"].values())==v["policies"])
    for domain,panels in joint.items():
        for name in ("development","test"):
            r = panels[name]
            sums,sources = Counter(),Counter()
            for ids,score,*split in r["coefficients"]:
                check(sum(split)==score)
                if ids and score:
                    sums[str(len(ids))] += 1
                if ids and any(split):
                    sources[str(len(ids))] += 1
            check(dict(sums)==r["aggregate"] and dict(sources)==r["all_sources"])
            stats[domain+"/"+name] = [sum(sums.values()),sum(sources.values())]
    return stats


def by_name(b):
    records = [line.split("\trefs/heads/") for line in b.decode().splitlines()]
    mapping = {k:h for h,k in records}
    check(len(records)==len(mapping))
    return mapping


def run(old,root):
    files = {}
    for r in json.loads((HERE/"source88.json").read_bytes()):
        for path,sha in r["files"]:
            b = read(root/"delta"/r["commit"]/path,sha)
            name = Path(path).name
            check(name not in files)
            files[name] = json.loads(b) if name.endswith(".json") else by_name(b)
    scans = []
    for i,r in enumerate(json.loads((HERE/"snap88.json").read_bytes())):
        heads = source(old,i)
        row = scan(heads,r,root)
        mid = files[("h2153.tsv","c2153.tsv")[i]]
        check(heads.keys()==mid.keys() and heads["main"]==mid["main"])
        scans.append(dict(heads=len(heads),changed=sum(v!=heads[k] for k,v in mid.items()),
                          mid=fold(mid),end=row["end"]))
    a,b = files["changes2153.json"],files["moved2153.json"]
    for name in ("hepta","chain"):
        check([(x["before"],x["after"],x.get("self_excluded",False)) for x in a[name]]
              ==list(map(tuple,b[name])))
    c,h = files["public_fit_434k.json"],files["public_fit_heads_434k.json"]
    check(c["newer"]==h["heads_digest"] and h["refs"]==scans[1]["heads"])
    check(c["against_source"]["matching"]==h["union"]["new_path_blob_distinct_upper"])
    check(all(p["branches"]==h["refs"] and list(p["object_counts"].values())==[h["refs"]]
              for p in h["official"].values()))
    v,z = files["variants_2153.json"],files["hepta_trees_2153.json"]
    check(sum(x["heads"] for x in v["combinations"])==z["snapshot"]["count"]==scans[0]["heads"])
    check(sum(x["heads"] for x in v["combinations"] if len(x["defined"])==11)==v["joint"]["heads"])
    return dict(branches=scans,reported=dict(matches=c["against_source"]["matching"],
                new=c["against_source_and_434j"]["matching"],pairs=c["pairs_by_snapshot"][-1],
                bodies=c["opened_candidate_bodies"],files=c["verified_independent_files"],
                declared=v["joint"]["heads"],fixture=v["observation_impl"],blobs=z["distinct_blob_ids"]),
                ticket=ticket(files["score.json"],files["diagnosis.json"]),
                counts=moments(files["joint_counts.json"],files["route_moments.json"]),
                priced=prices(files["priced_shards.json"],files["priced_totals.json"]),production=False)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))

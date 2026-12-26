"""Reconcile a paginated read of current branches with two published Git snapshots."""
from collections import Counter
from fractions import Fraction
from hashlib import sha1,sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise ValueError("snapshot differs")


def read(path,sha):
    b = path.read_bytes()
    check(sha1(b"blob %d\0"%len(b)+b).hexdigest()==sha)
    return b


def fold(names):
    return sha256("".join(f"{sha}\trefs/heads/{name}\n"
                          for name,sha in sorted(names.items())).encode()).hexdigest()


def branches(row,old,base):
    items = [s.split("\trefs/heads/") for s in old.decode().splitlines()]
    current = {b:a for a,b in items}
    sweep = row["sweep"]
    check(not sweep["added"] and not sweep["del"] and len(items)==len(current)==sweep["size"])
    before = fold(current)
    check(current["main"]==sweep["main"] and len(row["changes"])==len(sweep["moves"]))
    bodies = []
    for (branch,previous,new),record in zip(sweep["moves"],row["changes"],strict=True):
        check(current[branch]==previous and previous!=new and record["status"]=="ahead")
        check([branch,previous,new]==[record[k] for k in ("branch","from","to")])
        current[branch] = new
        for p,sha in record["docs"]:
            check(not Path(p).is_absolute() and ".." not in Path(p).parts and p.endswith(".md"))
            bodies.append(len(read(base/"delta"/new/p,sha)))
    check(len(set(current.values()))==sweep["distinct"])
    return dict(heads=len(current),different=sweep["distinct"],start=before,end=fold(current),
                bodies=len(bodies),bytes=sum(bodies),moves=len(sweep["moves"]),
                paths=sum(r["paths"] for r in row["changes"]),
                commits=sum(r["commits"] for r in row["changes"]))


def pilot(files):
    totals = files["pilot_totals.json"]
    shards = files["pilot_shards.json"]
    check(len(shards)==5 and len(totals)==8)
    cases = {}
    for key,row in totals.items():
        c = Counter()
        for part in shards:
            c.update(part["data"][key])
        check(dict(c)==row["counts"] and c["n"]==1280)
        saved = c["baseline"]-c["paid"]
        check(saved==row["draws_saved"] and row["round_delta"]==c["rounds"]-c["direct_rounds"])
        values = row["savings_units_100"]
        if row["valid"]:
            check(all(100*saved-int(p)*c["proxy"]==v for p,v in values.items()))
            if c["proxy"]:
                check(Fraction(saved,c["proxy"])==Fraction(row["ceiling"]))
        else:
            check(values is None and row["ceiling"] is None)
        cases[key] = [c["bad"],c["bad_direct"],values["1"] if values else None]
    return cases


def check_prior(files,scans):
    changes = files["changes2112.json"]
    moved = files["moved2112.json"]
    for name in ("hepta","chain"):
        check([(x["before"],x["after"],x.get("self_excluded",False)) for x in changes[name]]
              ==list(map(tuple,moved[name])))
    h = files["hepta_trees_2112.json"]
    v = files["variants_2112.json"]
    check(sum(k["heads"] for k in v["combinations"])==scans[0]["heads"])
    check(v["joint"]["heads"]==sum(t["heads"] for t in v["combinations"] if len(t["defined"])==11))
    c = files["public_fit_434j.json"]
    j = files["public_fit_heads_434j.json"]
    check(c["newer"]==j["heads_digest"] and j["refs"]==scans[1]["heads"])
    check(all(p["branches"]==j["refs"] and list(p["object_counts"].values())==[j["refs"]]
              for p in j["official"].values()))
    check(c["against_source"]["matching"]==j["union"]["new_path_blob_distinct_upper"])
    return dict(declared=v["joint"]["heads"],implementations=v["observation_impl"],
                blobs=h["distinct_blob_ids"],main=h["main"]["commit"],changed=c["branches_changed"],
                ceiling=c["against_source"]["matching"],fresh=c["against_source_and_434i"]["matching"],
                authorized=c["authority"],independent=c["verified_independent_files"])


def run(root):
    refs = json.loads((HERE/"snap82.json").read_bytes())
    files = {}
    for n,row in enumerate(refs):
        for path,h in row["files"]:
            raw = read(root/str(n)/path,h)
            if path.endswith(".tsv"):
                files[Path(path).name] = raw
            else:
                files[Path(path).name] = json.loads(raw)
    scans = [branches(row,files[name],root) for row,name in zip(refs,("h2112.tsv","c2112.tsv"),strict=True)]
    return dict(scans=scans,reported=check_prior(files,scans),pilot=pilot(files),production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))

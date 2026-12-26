"""Bound separate expert routing with previously paid, individually aligned expert actions."""
from collections import Counter
import json
from pathlib import Path
from struct import iter_unpack
import sys

from coverage_check import raw_table as second
from retention_check import FIXED,raw_table as first
from weekly_verify import HERE,base_bits,choose,cost,fingerprint,prices,read_json,require


def records(file,pin):
    require(fingerprint(file)==pin,"action commitment")
    items = [json.loads(line) for line in file.read_bytes().splitlines()]
    require([r["sequence"] for r in items]==list(range(50)),"requests")
    return items


def panel(folder,live,label,w):
    old = label=="retention"
    raw = first if old else second
    prior = read_json(f"{label}_fit{w}.json")
    data = read_json(f"{label}_results{w}.json")
    plan = read_json("hh_transfer_fits.json" if old else "household_fits.json")[str(w)]
    report = read_json("hh_transfer_check.json" if old else "household_check.json")
    terms = prices(raw(folder/"parts",w,"A",140))
    c = raw(folder/"parts",w,"C",168)
    pay = folder/f"service{w}"/"forward"
    cold = pay.parent/"cold"
    stamps = data["traces"]
    require(fingerprint(HERE/f"{label}_fit{w}.json")==data["training"],"training")
    require(plan["reports"]["G"]==fingerprint(live/f"{w}G.train.json"),"record")
    traces = records(pay/"actions",stamps["actions"])
    require(fingerprint(cold/"actions")==stamps["actions"],"cold")
    receipt = report["waves"][w]
    parent_hash = receipt["bills"]["G"] if old else receipt["first"]
    parent = records(live/f"{w}G.serve"/"actions",parent_hash["actions"])
    require(stamps["G"]==parent_hash["paid"] and fingerprint(pay/"G")==stamps["G"],"G calls")
    billed = {}
    for name in FIXED:
        require(stamps[name]==fingerprint(pay/name)==fingerprint(cold/name),"readback")
        billed[name] = iter(iter_unpack(">IQ",(pay/name).read_bytes()))
    output = []
    for g,item in enumerate(plan["records"]):
        entry = prior["training"][g]
        ref,keys = item["gepa"],item["chosen"]
        choice = entry["search"]["gepa"] if old else entry["search"]["G"]["winner"]
        require(entry["group"]==item["group"]==g and ref==choice and len(keys)==37,"group")
        size = {}
        for model in FIXED:
            form = entry["files"][model]
            image = folder/f"models{w}"/f"{g}-{model}.nodes"
            require(fingerprint(image)==form["sha256"] and image.stat().st_size==form["bytes"],"artifact")
            size[model] = form["bytes"]
        require(entry["files"][ref]["sha256"]==item["G"],"kept model")
        extra = {v:dict(bytes=size[v],homes=keys.count(v),loss=0,hits=0,changed=0,swaps=0)
                 for v in FIXED if v!=ref and v in keys}
        output.append(dict(wave=w,group=g,parent=ref,size=size[ref],extra=extra))
    counts = [{k:Counter() for k in FIXED} for _ in range(10)]
    for i,(all_views,before) in enumerate(zip(traces,parent,strict=True)):
        week,g = divmod(i,10)
        group = output[g]
        ref = group["parent"]
        require(all_views["bits"]["G"]==all_views["bits"][ref]==before["bits"],"parent action")
        require(all_views["scores"][ref]==before["rank"],"parent score")
        for h,col in enumerate(range(g+1,371,10)):
            start = week*28
            old_values,y = c[col][start:start+28],c[col][start+28:start+56]
            p,cut = terms[col]
            base = base_bits(old_values,cut)
            cases = {}
            for v in FIXED:
                bits = all_views["bits"][v][h]
                require(bits==choose(all_views["scores"][v][h],base),"independent rank")
                require(len(bits)==28 and sum(bits)==sum(base),"quota")
                for j,b in enumerate(bits):
                    if b:
                        require(next(billed[v],None)==((i*37+h)*28+j,y[j]),"purchase")
                loss,hits = cost(old_values,y,p,bits)
                counts[g][v].update(loss=loss,hits=hits,reads=sum(bits))
                cases[v] = loss,hits,bits
            key = plan["records"][g]["chosen"][h]
            loss,hits,bits = cases[key]
            price,gain,orig = cases[ref]
            steps = sum(u!=v for u,v in zip(bits,orig,strict=True))
            require(steps%2==0,"exchange")
            if key!=ref:
                v = group["extra"][key]
                v["loss"] += loss-price
                v["hits"] += hits-gain
                v["changed"] += int(steps!=0)
                v["swaps"] += steps//2
            else:
                require(bits==before["bits"][h] and all_views["scores"][key][h]==before["rank"][h],"isolated")
    require(all(next(seq,None) is None for seq in billed.values()),"read count")
    for g,v in enumerate(output):
        prior_scores = data["groups"][g]
        require(all(counts[g][key]==prior_scores[key] for key in FIXED),"existing scores")
        require(counts[g][v["parent"]]==prior_scores["G"],"original G")
        v["baseline"] = prior_scores["G"]
        v["mixed"] = report["rows"][10*w+g]["H"] if old else receipt["H"][g]
        v["flat"] = prior_scores["flat"]
        v["slow"] = prior_scores["slow"]
    return output


def reconstruct(a,b,ra,rb):
    return {key:[row for w in range(3) for row in panel(folder,live,key,w)]
            for key,folder,live in [("retention",a,ra),("coverage",b,rb)]}


if __name__=="__main__":
    print(json.dumps(reconstruct(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))

"""Read raw London records and separately traverse each fitted image for all the delivered actions."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from struct import iter_unpack,unpack_from
import sys

import numpy as np

from coverage_check import raw_table
from retention_check import columns
from weekly_verify import HERE,base_bits,choose,cost,fingerprint,prices,require,read_json


def trees(path,digest):
    # Absolute node offsets, independent of weekly_frozen's local traversal.
    raw = path.read_bytes()
    require(sha256(raw).hexdigest()==digest,"artifact")
    counts = unpack_from("<48I",raw)
    rows = np.array(list(iter_unpack("<iiidd",raw[192:])))
    require(len(rows)==sum(counts),"length")
    bases = np.cumsum((0,*counts[:-1]))
    start = np.repeat(bases,counts)
    left,right,feature = (rows[:,i].astype(int) for i in range(3))
    def predict(data):
        pointers = np.repeat(bases[:,None],len(data),axis=1)
        for _ in range(max(counts)):
            t,j = np.nonzero(left[pointers]!=-1)
            if not len(t):
                break
            pos = pointers[t,j]
            high = data[j,feature[pos]].astype(float)>rows[pos,3]
            pointers[t,j] = start[pos]+np.where(high,right[pos],left[pos])
        require(np.all(left[pointers]==-1),"termination")
        v = np.zeros(37*28,dtype=float)
        for tree in rows[pointers,4]:
            v += tree
        return [[round(float(x)*10**6) for x in row] for row in (v/48).reshape(37,28)]
    return predict


def result(root,wave,arm,freeze,terms,c):
    key = str(wave)+arm
    path = root/f"{key}.serve.json"
    r = json.loads(path.read_bytes())
    require(r["wave"]==wave and r["arm"]==arm and r["training"]==freeze["reports"][arm],"service")
    require(path.read_bytes()==(root/f"{key}.cold.json").read_bytes(),"restart")
    first = root/f"{key}.serve"
    again = root/f"{key}.cold"
    for name in ("inputs","actions","paid"):
        require(fingerprint(first/name)==r["digests"][name] and
                (first/name).read_bytes()==(again/name).read_bytes(),"cold readback")
    reads = iter(iter_unpack(">IQ",(first/"paid").read_bytes()))
    records = freeze["records"]
    fitted = [trees(root/key/f"group{g}",v[arm]) for g,v in enumerate(records)]
    requests = (first/"inputs").read_bytes().splitlines()
    outputs = (first/"actions").read_bytes().splitlines()
    require(len(requests)==len(outputs)==50,"all deliveries")
    groups = [Counter() for _ in range(10)]
    actions = {}
    for i,(ask,sent) in enumerate(zip(requests,outputs,strict=True)):
        w,g = divmod(i,10)
        j = 28*w
        ids = list(range(1+g,371,10))
        expected = [[col,*c[col][j:j+28]] for col in ids]
        require(json.loads(ask)==dict(sequence=i,cache=expected),"visible rows")
        reply = json.loads(sent)
        selection = [records[g]["gepa"]]*37 if arm=="G" else records[g]["chosen"]
        data = np.vstack([columns(row[1:],c[row[0]][:j],terms[row[0]][0])[name]
                          for row,name in zip(expected,selection,strict=True)])
        estimates = fitted[g](data)
        require(reply["sequence"]==i and reply["rank"]==estimates and len(reply["bits"])==37,"predictions")
        for k,col in enumerate(ids):
            p,h = terms[col]
            x = c[col][j:j+28]
            y = c[col][j+28:j+56]
            base = base_bits(x,h)
            bits = choose(estimates[k],base)
            require(reply["bits"][k]==bits and sum(bits)==sum(base),"rank and quota")
            for local,b in enumerate(bits):
                if b:
                    require(next(reads,None)==((i*37+k)*28+local,y[local]),"ordered paid read")
            fee,hits = cost(x,y,p,bits)
            groups[g].update(loss=fee,hits=hits,reads=sum(bits))
            actions[g,k,w] = (bits,hits,fee)
    require(next(reads,None) is None and r["reads"]==sum(a["reads"] for a in groups),"all payments")
    require(r["bytes"]==8*r["reads"] and r["requests"]==51800,"request count")
    return groups,actions,r["digests"]


def compare(root,parts):
    booked = read_json("household_fits.json")
    summary = Counter()
    all_rows = []
    totals = {k:Counter() for k in ("G","H","S","flat","slow")}
    affected = {k:Counter() for k in ("switched","same")}
    for wave in range(3):
        frozen = booked[str(wave)]
        terms = prices(raw_table(parts,wave,"A",140))
        c = raw_table(parts,wave,"C",168)
        prior = read_json(f"coverage_results{wave}.json")
        g0,actions_g,first = result(root,wave,"G",frozen,terms,c)
        h0,actions_h,second = result(root,wave,"H",frozen,terms,c)
        require(first["inputs"]==second["inputs"] and first["paid"]==prior["traces"]["G"],"independent inputs")
        wins = ties = 0
        for j,(before,after) in enumerate(zip(g0,h0,strict=True)):
            require(before==prior["groups"][j]["G"] and before["reads"]==after["reads"],"same GEPA")
            for label in totals:
                totals[label].update(after if label=="H" else prior["groups"][j][label])
            wins += after["loss"]<before["loss"]
            ties += after["loss"]==before["loss"]
        for g,item in enumerate(frozen["records"]):
            for k,chosen in enumerate(item["chosen"]):
                values = affected["same" if chosen==item["gepa"] else "switched"]
                values.update(homes=1)
                changed = 0
                for w in range(5):
                    old,hit,fee = actions_g[g,k,w]
                    new,hits,loss = actions_h[g,k,w]
                    diff = sum(x!=y for x,y in zip(old,new,strict=True))
                    require(diff%2==0 and sum(old)==sum(new),"paired swaps")
                    changed += diff
                    values.update(swaps=diff//2,weeks_changed=int(bool(diff)),hits=hits-hit,loss=loss-fee)
                values.update(homes_changed=int(bool(changed)))
        saving = sum(b["loss"]-a["loss"] for a,b in zip(g0,h0,strict=True))
        summary.update(wins=wins,ties=ties,losses=10-wins-ties,periods=int(saving<0),
                       calls=frozen["calls"],requests=51800)
        all_rows.append(dict(wave=wave,delta=saving,G=g0,H=h0,first=first,second=second))
    h = totals["H"]
    require(sum(a["homes"] for a in affected.values())==1110,"all homes")
    for k in ("loss","hits"):
        require(sum(a[k] for a in affected.values())==h[k]-totals["G"][k],"attribution")
    checks = {key:h["loss"]<d["loss"] and h["hits"]>=d["hits"]
              for key,d in totals.items() if key!="H"}
    checks.update(wins=summary["wins"]>=24,periods=summary["periods"]==3)
    return dict(terms=summary,waves=all_rows,totals=totals,changes=affected,checks=checks,
                quality_passed=all(checks.values()),freeze=fingerprint(HERE/"household_fits.json"))


if __name__=="__main__":
    print(json.dumps(compare(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))

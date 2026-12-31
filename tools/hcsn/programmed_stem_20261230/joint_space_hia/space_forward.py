"""Consume frozen spatial Q48 fields with the unchanged native age-transfer kernel."""
from pathlib import Path
import base64
import hashlib
import json
import sys
import zlib

D = Path(__file__).resolve().parent
ROOT = D.parent.parent
WORK = ROOT/"work"
E = ROOT/"engine"
PRIOR = E/"joint_renewal_hia"
SOURCE = WORK/"space31"
REVIEW = "379e910fe4c1c798ca67ca1bbd91a4afe1c4ef4559d24cb1b730de568f1e7394"
SPACE = "9381b8ed757d6367e77a14417d5dfa374e6cdf8ffbdddad5122e26cd725e1d8c"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(ok,why="space replay"):
    if not ok:
        raise ValueError(why)


def bind():
    receipt = PRIOR/"REVIEW.sha256"
    require(digest(receipt.read_bytes())==REVIEW)
    for line in receipt.read_text().splitlines():
        code,name = line.split("  ")
        p = PRIOR/name
        require(p.parent==PRIOR and not p.is_symlink() and digest(p.read_bytes())==code,name)


bind()
sys.path.insert(0,str(PRIOR))
import age_native
from age_fields import Q,S,K,binary,sources,BASE,SPLIT,start,F
from age_panel import run_one
from age_oracle import Bridge,dot

for module in ("age_native","age_runtime","age_emit","age_fields","age_oracle","age_panel"):
    require(Path(sys.modules[module].__file__).resolve().parent==PRIOR,module)
age_native.SCRATCH = WORK/"space_hia31"


def save(name,data):
    raw = (json.dumps(data,sort_keys=True,indent=1,allow_nan=False)+"\n").encode()
    p = D/name
    if p.exists():
        require(p.read_bytes()==raw,name)
    else:
        with p.open("xb") as fp:
            fp.write(raw)
    print(name,digest(raw),flush=True)


def manifest():
    raw = (SOURCE/"RESULTS.json").read_bytes()
    require(digest(raw)==SPACE)
    data = json.loads(raw)
    require(len(data["cases"])==12)
    for name,sha in data["pins"].items():
        require(name in ("space.py","PLAN_ZH.md","basis.py"))
        require(digest((E/"joint_space"/name).read_bytes())==sha)
    return data


def verify_defects(p,r,ref,defects):
    last = [0]*len(r)
    require(len(defects)==len(ref)-1)
    for k,current in enumerate(defects,1):
        require(len(current)==len(p))
        lower,upper = zip(*ref[k-1])
        for i,row in enumerate(p):
            a,b = ref[k][i]
            left = a*Q-r[i]*S-dot(row,upper)
            right = b*Q-r[i]*S-dot(row,lower)
            target = max(-left,right)+dot(row,last)
            require(left<=right and (current[i]-1)*Q<target<=current[i]*Q,("residual",k,i))
        last = current


def field_inputs():
    released = {z["key"]:z for z in manifest()["cases"]}
    portable = json.loads((SOURCE/"Q48.json").read_bytes())
    require(set(released)==set(portable))
    for prev,L,split,old_blob,old,old_r,v,_,_ in sources():
        if prev.get("kind")!="moment":
            continue
        require(split==1)
        m,n = len(old),8*L+4
        x = sorted([F(i,4*L) for i in range(1,16*L,2)]+[F(".25"),F(".45"),F(".85"),F("1.25")])
        atoms = [x.index(F(z)) for z in (".25",".45",".85","1.25")]
        for kind in ("quadratic","center"):
            name = kind+"_"+prev["key"].removeprefix("moment_")
            item = released[name]
            require(item["L"]==L and item["source"]==prev["source"])
            b,p,r,detail = binary(SOURCE,item,m)
            require(zlib.decompress(base64.b64decode(portable[name],validate=True))==b,"portable Q48")
            require(r==old_r and old[n:]==p[n:],"unchanged ages")
            diff = []
            for i in range(n):
                require(p[i][n:]==old[i][n:] and sum(p[i][:n])==sum(old[i][:n]))
                require(all(p[i][j]==0 for j in atoms),"interpolation destination")
                diff.append(sum(abs(y-z) for y,z in zip(p[i],old[i],strict=True)))
            changed = dict(active_rows=n,changed=sum(t!=0 for t in diff),
                           max_l1_units=max(diff),moment=prev["field"])
            defect = [row["defect"] for row in detail["proof"]]
            verify_defects(p,r,v,defect)
            yield (item,L,1,b,p,r,v,defect,detail["runs"]),changed


def exercise(fn,inputs,changes):
    item,L,split,b,p,r,v,defects,runs = inputs
    m = len(r)
    bridge = Bridge(fn,b,m,split)
    for i in range(m):
        state = [Q*int(j==i) for j in range(m)]
        seen = bridge.activate(state,0,0)
        require(seen[:m]==p[i] and seen[-5:]==(0,r[i],0,r[i],0))
    output = [run_one(fn,item,L,1,b,p,r,v,defects,run,i) for i,run in enumerate(runs)]
    require(len(output)==2)
    return dict(key=item["key"],mode=item["kind"],m=m,L=L,field=item["field"],proof=item["proof"],
                checked_basis=m,defect_cells=len(defects)*m,changes=changes,runs=output)


def comparison(result,baseline):
    tables = {}
    for p in result+baseline:
        if p["mode"]=="half":
            continue
        mapping = tables.setdefault(p["mode"],{})
        for run in p["runs"]:
            for z in run["metrics"]:
                key = (p["key"][-4:],run["initial"],z["k"])
                require(key not in mapping)
                mapping[key] = z
    stats = {}
    own = tables["quadratic"]
    require(len(own)==36)
    for name,values in tables.items():
        require(values.keys()==own.keys())
        rows = list(values.values())
        score = [sum(z["native_deviation"] for z in rows),max(z["native_deviation"] for z in rows)]
        score.extend(max(v["native_bound"] for k,v in values.items() if k[0].endswith(str(L))) for L in (4,8))
        worse = [list(k) for k in sorted(own) if own[k]["native_deviation"]>values[k]["native_deviation"]]
        equal = [list(k) for k in sorted(own) if own[k]["native_deviation"]==values[k]["native_deviation"]]
        stats[name] = dict(sum_max_coarse_fine=score,quadratic_worse=worse,quadratic_equal=equal,
                           fit=sum(z["native_bound_within_cap"] for z in rows))
    for row in stats.values():
        row["quadratic_smaller"] = [a<b for a,b in zip(stats["quadratic"]["sum_max_coarse_fine"],
                                                      row["sum_max_coarse_fine"],strict=True)]
    return stats


if __name__=="__main__":
    previous = json.loads((PRIOR/"REPLAY.json").read_bytes())
    with age_native.build() as (fn,receipt):
        require(receipt==previous["build"],"native code changed")
        records = [exercise(fn,inputs,delta) for inputs,delta in field_inputs()]
    require(len(records)==12)
    stats = comparison(records,previous["panels"])
    save("SPACE_REPLAY.json",dict(frozen=REVIEW,inputs=SPACE,scale=K,build=receipt,
                                  panels=records,summary=stats))
    bind()
    print(json.dumps(stats,sort_keys=True))

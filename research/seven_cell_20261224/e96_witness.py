"""Check three reference directions and derive a uniform storage error budget."""
from fractions import Fraction as F
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import sys

from room_data import check,digest,encode

HERE=Path(__file__).resolve().parent
SEEDS=(7103,8207,9301)
G=1<<160
HI=1<<224
REV="59b2456f77900d2b8914601f5324f819dab92b20"


def number(x):
    return F(int(x["numerator_hex"],16),int(x["denominator_hex"],16))


def integer(x):
    t=number(x)*G
    check(t.denominator==1,"dyadic")
    return t.numerator


def packet(root):
    source=root/"numeric_vertex_actual_v2"
    path=root/"per_input_mac_actual_v1/MANIFEST.json"
    base=json.loads(path.read_bytes())["files"]
    products=source/"CHECK_PRODUCTS.jsonl.gz"
    fields=[json.loads(b) for b in gzip.open(products)]
    check(len(fields)==6432,"product count")
    result=[]
    def read(f):
        return json.loads((source/f).read_bytes())
    for j,s in enumerate(SEEDS):
        prefix=f"S{s}_"
        d=read(prefix+"independent_check.json")
        primary,inside=[read(prefix+k+"_proposal.json") for k in ("uniform","interior")]
        check(d["seed"]==primary["seed"]==inside["seed"]==s and d["complete"] and
              d["positive_direction_verified"] and d["verified_witness_all_2048_original_rows"] and
              not d["actual_endpoints_evaluated"],"original witness")
        z=[number(p) for p in d["point"]]
        a=number(d["alpha"])
        check(len(z)==96 and max(map(abs,z))<=1 and a==1-F(1,2**20),"direction")
        check(z==[a*F(float.fromhex(x))+(1-a)*F(float.fromhex(y)) for x,y in zip(
              primary["point_hex"],inside["point_hex"],strict=True)],"proposal lineage")
        bounds=[]
        for i,r in enumerate(fields[j*2144:(j+1)*2144]):
            k,m=(("chosen_hard_bounds",0) if i<1536 else
                 ("chosen_root_bounds",1536) if i<2048 else ("original_dual_residual_bounds",2048))
            check((r["api"],r["group"],r["index"])==(prefix+"independent_check",k,i-m),"order")
            lo,hi=integer(r["value"]["lo"]),integer(r["value"]["hi"])
            check(lo<=hi and (hi<=0 if i<1536 else lo>0 if i<2048 else True),"directed feasibility")
            bounds.append([lo,hi])
        upper=integer(d["closed_root_upper"])
        lower=integer(d["uniform_root_lower"])
        gap=integer(d["objective_gap_upper"])
        check(upper==sum(max(-lo,hi) for lo,hi in bounds[2048:]) and
              lower==integer(d["chosen_uniform_bounds"]["lo"])>0 and upper-lower==gap and
              0<=F(gap,G)<F(5,10**14),"objective bracket")
        result.append(dict(seed=s,point=[[v.numerator,v.denominator] for v in z],dual=primary["dual"],
                           data=base[f"{s}/VERTEX_ROWS.jsonl.gz"],upper=upper,lower=lower,
                           gap=gap,products=digest(encode(bounds))))
    return dict(commit=REV,seeds=result,manifest=digest(path.read_bytes()),records=digest(products.read_bytes()))


def ratio(x):
    a,b=int(x["numerator_hex"],16),int(x["denominator_hex"],16)
    check(b>0,"denominator")
    return a,b


def enclosure(row,point):
    # Directed rounding after each rational product, no floating-point acceptance.
    lower=upper=low224=high224=norm=0
    for (a,b),(x,y) in zip(row,point,strict=True):
        q,r=divmod((a*x)<<224,b*y)
        low224+=q
        high224+=q+(r!=0)
        l=q>>64
        lower+=l
        upper+=l+int(q!=(l<<64) or r!=0)
        norm+=((abs(a)<<224)+b-1)//b
    return lower,upper,low224,high224,norm


def verify(root,source):
    seed=source["seed"]
    path=root/str(seed)/"VERTEX_ROWS.jsonl.gz"
    buf=path.read_bytes()
    check(source["data"]==dict(bytes=len(buf),sha256=digest(buf)),"matrix digest")
    pairs=source["point"]
    check(len(pairs)==96 and all(abs(x)<=y and y>0 for x,y in pairs),"box")
    dual={s["row_index"]:F(float.fromhex(s["weight_hex"])) for s in source["dual"]}
    check(len(dual)==len(source["dual"]) and all(0<=i<2048 and t>=0 for i,t in dual.items()),"dual")
    residual=None
    bounds=[]
    ids=[]
    worst={}
    with gzip.open(io.BytesIO(buf)) as f:
        for i in range(2049):
            r=json.loads(next(f))
            check(r["row_number"]==i and r["seed"]==seed and r["epsilon"]==[1,512] and r["eta"]==5
                  and r["reference_only"] is True,"row identity")
            values=list(map(ratio,r["coefficients"]))
            check(len(values)==96,"inputs")
            lo,hi,left,right,norm=enclosure(values,pairs)
            if i==0:
                check(r["kind"]=="uniform_root_objective" and lo==source["lower"],"objective")
                residual=[list(enclosure([v],[(1,1)])[:2]) for v in values]
                target=(left,right)
                key="objective"
                slack=left
            else:
                idx=(i-1)%512
                hard=i<=1536
                key=("negative_quality_delta","pixel_delta","MAC_delta","root")[(i-1)//512]
                check(r["input_index"]==idx and r["relation"]==("<=0" if hard else ">0") and
                      r["kind"]==("hard_constraint" if hard else "root_improvement_constraint") and
                      (not hard or r["metric"]==key),"metric identity")
                if i<=512:
                    ids.append(r["identifier"])
                check(ids[idx]==r["identifier"],"same ID")
                bounds.append([lo,hi])
                slack=-right if hard else left
                if i-1 in dual:
                    lam=dual[i-1]*(-1 if hard else 1)
                    for j,v in enumerate(values):
                        u,b=enclosure([v],[(lam.numerator,lam.denominator)])[:2]
                        residual[j][0]+=u
                        residual[j][1]+=b
            check(slack>0 and norm>0,"strict positive margin")
            if key not in worst or slack*worst[key]["norm"]<worst[key]["slack"]*norm:
                worst[key]=dict(slack=slack,norm=norm,index=i)
        check(next(f,None) is None and len(set(ids))==512,"matrix population")
    check(digest(encode(bounds+residual))==source["products"],"all published 160-bit products")
    check(digest(path.read_bytes())==source["data"]["sha256"],"stable matrix")
    row=min(worst,key=lambda k:F(worst[k]["slack"],worst[k]["norm"]))
    radius=F(worst[row]["slack"],worst[row]["norm"])
    exponents=[]
    for k in range(8):
        distance=F(1,2**(4+k))
        # Uniform absolute error covers nearest-even and an optional inward neighbor.
        def acceptable(e):
            return (F(2)**e+distance)/2**52+F(1,2**1074)<radius*distance
        e=64
        while e>=-128 and not acceptable(e):
            e-=1
        check(-128<=e<64 and acceptable(e) and not acceptable(e+1),"finite range")
        exponents.append(e)
    return dict(seed=seed,target=target,rows=len(bounds),residual=len(residual),
                products=source["products"],matrix=source["data"],ids=digest(encode(ids)),
                worst=worst,limiting=row,margin=float(radius),baseline_log2=exponents)


if __name__=="__main__":
    if sys.argv[1]=="export":
        result=packet(Path(sys.argv[2]))
    else:
        p=json.loads((HERE/"e96_inputs.json").read_bytes())
        result=[verify(Path(sys.argv[1]),v) for v in p["seeds"]]
    sys.stdout.buffer.write(encode(result))

"""Check aggregate four-block receipts and the pre-ordered accuracy sign tests. Offline."""
from pathlib import Path
from fractions import Fraction as F
import math,hashlib,json,sys
ARMS=("main","previous","recent","broad","level","reset","ewma","linear","lag0","reverse","phase")
KEYS=("chance",)+ARMS[1:]
STAGES=(("chance",),("previous",),("reset","ewma","level"),("linear",))
SOURCE="a7848b98db21f5311a79dff33e47f5ac07479559830eb8b45b5225431d502ad0"
MODEL="85f5c892f926425e2aa64de8accecb77c69d02037f679b54a881834c171c08af"
WEIGHTS="cd110ee4d8674e50224c9d9b9cd151d2d3891ac46dbe4590940413d7154481b7"
NATIVE="ba39517d9fcd882d8f06484dcb7b90fee353d5522f8f839abb748ca60c70a6e3"
INTEGER="2534183c16d70b1815287d457e21271d44b38e7cdece642997133f94030a0816"
BINARY="9f132dd209c4e6fba83e1c89e34a263e4a445f32c622ad4424630bb9b22db06c"
DRIVER="24a72e619644a94ec84d070c631c65f4a9bd4047a83a3717b61f72b40994cbb5"

def need(x):
    if not x:raise ValueError("flow validation")
def sha(b):return hashlib.sha256(b).hexdigest()
def near(x,y):need(abs(x-y)<=2e-13)
def safeint(n):return type(n)==int and n>=0
def rate(counts):return (counts[1]+2*counts[2])/20

from functools import lru_cache

@lru_cache(None)
def compatible(counts):
    # Pair the ten half-unit differences in every possible way, without keeping identities.
    if not any(counts):return {(0,0)}
    a=list(counts)
    i=next(j for j,v in enumerate(a) if v)
    a[i]-=1
    result=set()
    for j,v in enumerate(a):
        if not v:continue
        b=a.copy()
        b[j]-=1
        for up,down in compatible(tuple(b)):
            result.add((up+int(i+j>4),down+int(i+j<4)))
    return result

def validate(s):
    need(s["people"]==5 and s["pairs"]==10)
    rates=s["rates"]
    tests=s["tests"]
    need(set(rates)==set(ARMS) and set(tests)==set(KEYS))
    for a in rates.values():need(0<=a["accuracy"]<=1 and -1<=a["margin"]<=1)
    row_total=None
    for k,data in tests.items():
        m=data["matrix"]
        need(len(m)==3 and all(len(r)==3 and all(safeint(x) for x in r) for r in m))
        rows=list(map(sum,m))
        cols=list(map(sum,zip(*m)))
        if row_total is None:row_total=rows
        need(sum(rows)==10 and row_total==rows)
        near(rate(rows),rates["main"]["accuracy"])
        if k=="chance":need(cols==[0,10,0])
        else:near(rate(cols),rates[k]["accuracy"])
        need(set(data["people"])=={"accuracy","margin"})
        for label,item in data["people"].items():
            base=rates[k][label] if k!="chance" else .5 if label=="accuracy" else 0.
            near(item["mean"],rates["main"][label]-base)
            a,b,c=[item[x] for x in ("up","down","flat")]
            need(all(map(safeint,(a,b,c))) and a+b+c==5)
            if label=="accuracy":
                # A person's total difference is in half-pair units from -4 to +4.
                pos=sum(m[i][j] for i in range(3) for j in range(i))
                neg=sum(m[i][j] for j in range(3) for i in range(j))
                diff=sum((i-j)*m[i][j] for i in range(3) for j in range(3))
                need(a<=pos and b<=neg and a-4*b<=diff<=4*a-b)
                counts=tuple(sum(m[i][j] for i in range(3) for j in range(3) if i-j==v) for v in range(-2,3))
                need((a,b) in compatible(counts))
            else:need(-2*b-1e-12<=5*item["mean"]<=2*a+1e-12)

def collect(root):
    records=[]
    seen=set()
    checks={}
    received=1048576
    last_errors=0
    driver=None
    for i in range(4):
        p=root/("history_av_clock_flow_%d.json"%i)
        need(p.is_file() and not p.is_symlink())
        b=p.read_bytes()
        checks[p.name]=sha(b)
        z=json.loads(b)
        need(z["block"]==i and z["segments"]==20 and z["weights"]==WEIGHTS)
        need(z["model"]==MODEL and z["source_sha256"]==SOURCE and z["driver"]["driver"]==DRIVER)
        if driver is None:driver=z["driver"]
        need(driver==z["driver"])
        h=z["hia"]
        need(h["compiler"]=="632c7a928a762b2de842fed56f4d658ad07ff675" and h["public"]==8)
        need(h["program_sha256"]=="55d4858a6e01796af4c1218f80c1feef3e2f8201c44a2e060e51c2c1538d5646")
        need(h["calls"]==12038)
        c=z["clock"]
        need(c["native"]==NATIVE and c["integer"]==INTEGER and c["binary"]==BINARY)
        need(c["matched_quantized"] is True and c["steps_each"]==929883 and c["batches"]==41)
        x=z["source"]
        tag=x["ordered_member_digest"]
        need(tag not in seen and len(bytes.fromhex(tag))==32)
        seen.add(tag)
        need(x["tail_and_member_checks"] and not x["physical_archive_digests_verified"])
        need(0<z["member_request_bytes"]<=40*(512*1024+1024))
        received+=z["member_request_bytes"]
        need(x["received_bytes"]==received<=x["requested_bytes"]<48*1024**2)
        need(x["transfer_errors"]>=last_errors and x["requests"]==2+40*(i+1)+x["transfer_errors"]<=220)
        last_errors=x["transfer_errors"]
        validate(z["summary"])
        records.append(z["summary"])
    return records,checks,dict(received=received,requests=x["requests"],errors=last_errors,
                     bytes_requested=x["requested_bytes"],steps_each=4*c["steps_each"],calls=4*h["calls"])
def test(records,key,label):
    rows=[r["tests"][key]["people"][label] for r in records]
    won,lost,flat=[sum(x[k] for x in rows) for k in ("up","down","flat")]
    n=won+lost
    prob=F(sum(math.comb(n,i) for i in range(won,n+1)),2**n)
    halves=[(a["mean"]+b["mean"])/2 for a,b in zip(rows[::2],rows[1::2])]
    return dict(up=won,down=lost,flat=flat,n=n,p=str(prob),p_value=float(prob),halves=halves,
                  mean=sum(halves)/2,threshold=bool(prob<=F(1,20) and min(halves)>1e-12))

def grade(records):
    tests={}
    for key in KEYS:
        m=[[sum(r["tests"][key]["matrix"][i][j] for r in records) for j in range(3)] for i in range(3)]
        changed=sum(m[i][j] for i in range(3) for j in range(3) if i!=j)
        tests[key]=dict(matrix=m,changed=changed,accuracy=test(records,key,"accuracy"),margin=test(records,key,"margin"))
    open_gate=True
    stages=[]
    for keys in STAGES:
        met=all(tests[k]["accuracy"]["threshold"] for k in keys)
        stages.append(dict(contrasts=keys,eligible=open_gate,passed=bool(open_gate and met)))
        open_gate=open_gate and met
    rates={k:{h:sum(r["rates"][k][h] for r in records)/4 for h in ("accuracy","margin")} for k in ARMS}
    return dict(pairs=40,people=20,rates=rates,tests=tests,stages=stages,
                main_ltw=list(map(sum,tests["chance"]["matrix"])),all_stages=open_gate)

if __name__=="__main__":
    records,pins,traffic=collect(Path(sys.argv[1]))
    z=grade(records)
    z.update(groups=pins,network_and_compute=traffic,source=sha(Path(__file__).read_bytes()))
    b=(json.dumps(z,indent=1,sort_keys=True,allow_nan=False)+"\n").encode()
    Path(sys.argv[2]).open("xb").write(b)
    print(len(b),sha(b))

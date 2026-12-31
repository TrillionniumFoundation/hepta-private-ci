"""Second, aggregate-only arithmetic check and sensitivity to unresolved participant magnitudes."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import sys,hashlib,json,itertools
def sha(x):return hashlib.sha256(x).hexdigest()
def need(x):
    if not x:raise ValueError("independent flow audit")

def tail(magnitudes,observed):
    dist={0:1}
    for u in magnitudes:
        d=Counter()
        for k,v in dist.items():
            d[k+u]+=v
            d[k-u]+=v
        dist=d
    need(sum(dist.values())==1<<len(magnitudes))
    return F(sum(v for k,v in dist.items() if k>=observed),1<<len(magnitudes))

def pairings(x):
    # Enumerate labeled matchings independently of the pre-registered count recursion.
    if not x:
        yield ()
        return
    for i in range(1,len(x)):
        for y in pairings(x[1:i]+x[i+1:]):
            yield (x[0]+x[i],)+y

def block(s,k):
    item=s["tests"][k]
    z=item["people"]["accuracy"]
    matrix=item["matrix"]
    diff=[]
    main=base=0
    for i,j in itertools.product(range(3),repeat=2):
        n=matrix[i][j]
        need(type(n)==int and n>=0)
        diff+=[i-j]*n
        main+=i*n
        base+=j*n
    need(len(diff)==10 and main/20==s["rates"]["main"]["accuracy"])
    need(base/20==(.5 if k=="chance" else s["rates"][k]["accuracy"]))
    need(sum(diff)/20==z["mean"])
    up,down,flat=[z[u] for u in ("up","down","flat")]
    valid=set()
    checked=0
    for candidate in pairings(diff):
        checked+=1
        if (sum(v>0 for v in candidate),sum(v<0 for v in candidate),candidate.count(0))!=(up,down,flat):continue
        valid.add(tuple(sorted(abs(t) for t in candidate if t)))
    need(checked==945 and valid)
    return (sum(diff),up,down,flat),valid

def audit(summaries,k,report):
    a,b=zip(*(block(s,k) for s in summaries))
    total,up,down,flat=list(map(sum,zip(*a)))
    primary=tail([1]*(up+down),up-down)
    z=report["tests"][k]["accuracy"]
    need((z["up"],z["down"],z["flat"])==(up,down,flat))
    need(primary==F(z["p"]) and abs(float(z["mean"])-total/80)<1e-12)
    halves=[(r[0]+s[0])/40 for r,s in zip(a[::2],a[1::2])]
    need(all(abs(v-w)<1e-12 for v,w in zip(halves,z["halves"])))
    met=primary<=F(1,20) and min(halves)>0
    need(met==z["threshold"])
    magnitudes={tuple(sorted(sum(p,()))) for p in itertools.product(*b)}
    weighted=[tail(m,total) for m in magnitudes]
    drop=[tail([1]*(up+down-r[1]-r[2]),up-down-r[1]+r[2]) for r in a]
    return dict(binary_delta=str(F(total,80)),sign_p=str(primary),meets_threshold=met,
           compatible_magnitude_histograms=len(magnitudes),
           conditional_tail_interval=[str(min(weighted)),str(max(weighted))],
           leave_one_block_out_sign_interval=[str(min(drop)),str(max(drop))])

def run(root,grade):
    result=json.loads(grade.read_bytes())
    need(result["source"]=="3b4233958e1aed9a71f9fa823200213ca601cf40d59407f2a1a1290ea0a82b00")
    summaries=[]
    for i in range(4):
        p=root/("history_av_clock_flow_%d.json"%i)
        b=p.read_bytes()
        need(result["groups"][p.name]==sha(b))
        summaries.append(json.loads(b)["summary"])
    out={k:audit(summaries,k,result) for k in result["tests"]}
    stages=(["chance"],["previous"],["reset","ewma","level"],["linear"])
    ok=True
    for keys,test in zip(stages,result["stages"],strict=True):
        need(keys==test["contrasts"] and ok==test["eligible"])
        ok=ok and all(out[k]["meets_threshold"] for k in keys)
        need(ok==test["passed"])
    need(ok==result["all_stages"])
    return dict(summary=out,primary_reproduced=True,total_matchings_checked=945*len(out)*4,
        grade=sha(grade.read_bytes()),source=sha(Path(__file__).read_bytes()),
        scope="Sensitivity intervals use aggregate-compatible participant magnitudes. No extra confirmatory tests.")

if __name__=="__main__":
    z=run(Path(sys.argv[1]),Path(sys.argv[2]))
    b=(json.dumps(z,indent=1,sort_keys=True,allow_nan=False)+"\n").encode()
    Path(sys.argv[3]).open("xb").write(b)
    print(len(b),sha(b))

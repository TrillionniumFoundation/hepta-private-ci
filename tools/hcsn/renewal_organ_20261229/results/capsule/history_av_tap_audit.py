"""Secondary aggregate checks independent of the frozen scoring implementation."""
from pathlib import Path
from fractions import Fraction
import json,hashlib,sys,itertools
from functools import lru_cache
def sha(b):return hashlib.sha256(b).hexdigest()
def need(x):
    if not x:raise ValueError("timing audit")
def hist(z):return tuple(sum(z[i][j] for i in range(3) for j in range(3) if i-j==v)for v in range(-2,3))
def sub(x,y):
    z=tuple(a-b for a,b in zip(x,y))
    need(min(z)>=0)
    return z
def diff(b):return sum((i-2)*v for i,v in enumerate(b))
def drop(s,k):
    if s[k]==0:return None
    return tuple(v-int(i==k)for i,v in enumerate(s))
def signs(row):return tuple(row[1:4])
def cat(x):return (0 if x>0 else 1 if x<0 else 2)
@lru_cache(None)
def parts(c,n):
    z=[b for b in itertools.product(*(range(min(x,n)+1)for x in c))if sum(b)==n]
    z.sort(key=lambda v:abs(5*diff(v)-diff(c)))
    return tuple((diff(a),sub(c,a))for a in z)
@lru_cache(None)
def neat(c,s):
    if not any(s):return not any(c)
    for score,a in parts(c,2):
        v=drop(s,cat(score))
        if v is not None and neat(a,v):return True
    return False
@lru_cache(None)
def nested(o,e,s,t):
    if not any(s):return not any(t) and not any(o)and not any(e)
    for i,x in parts(o,8):
        a=drop(s,cat(i))
        if a is None:continue
        for j,y in parts(e,8):
            b=drop(t,cat(i+j))
            if b is not None and nested(x,y,a,b):return True
    return False
def tail(pos,neg):
    q=[1]
    for _ in range(pos+neg):q=[a+b for a,b in zip([0]+q,q+[0])]
    return Fraction(sum(q[pos:]),sum(q))
def pchecks(groups,report,key):
    z=[g["shift"]["tests"][key]for g in groups]
    _,plus,minus,flat=[sum(y)for y in zip(*(row[:4]for row in z))]
    rp=report["shift"]["tests"][key]
    prob=tail(plus,minus)
    need(Fraction(rp["p"])==prob and [plus,minus,flat]==[rp["up"],rp["down"],rp["flat"]])
    need((prob<=Fraction(1,20)and z[0][0]+z[1][0]>0 and z[2][0]+z[3][0]>0)==rp["passes"])
    omit=[tail(plus-p,minus-n)for _,p,n,_,_ in z]
    return dict(p=str(prob),omit_low=str(min(omit)),omit_high=str(max(omit)))
def values(g,mode):
    b=g[mode]
    def count(k):
        z=b["tests"][k][-1]
        return sum(z[i][j]for i in range(3)for j in range(3)if i!=j)
    return [b["n"],*(b["arms"][k][-1]for k in ("main","wrong","cold")),
            *(count(k)for k in ("cold","carry","wrong","loose","ungated"))]
def limits(mode,v):
    n,a,b,c,d,e,f,l,u=v
    need((a+b-2*c)%2==0)
    surplus=(a+b-2*c)//2
    gap=abs(b-a)//2
    out=[]
    for count in range(max(d,e,f),n-max(l,u)+1):
        if surplus+gap>1024*count or surplus<0:continue
        if mode=="clean":
            need(a==b and c==0)
            if 384*count<=a<=1024*count:out.append(count)
            continue
        for small in range(max(0,count-n//2),min(n//2,count)+1):
            large=count-small
            i,j=(1,3)if mode=="odd"else(2,4)
            if gap>256*(small*i+large*j):continue
            if surplus>256*(small*(4-i)+large*(4-j)):continue
            if mode=="odd"and surplus<128*small:continue
            out.append(count)
            break
    need(out)
    return out
def counts(z):
    g=z["summary"]
    o=values(g,"odd")
    e=sub(values(g,"shift"),o)
    c=values(g,"clean")
    candidates=[limits(k,v)for k,v in (("odd",o),("even",e),("clean",c))]
    ok=[row for row in itertools.product(*candidates)if sum(row)==z["editor"]["edited"]]
    need(ok)
    return [[min(z),max(z)]for z in zip(*ok)]
def audit(root,grade,dest):
    result=json.loads(grade.read_bytes())
    need(result["source"]=="169688c01c2ee61a3463cb7527b713c9c21c1330a15bd2a8afbf35d8e61fb8c4")
    groups=[]
    edits=[]
    checked=0
    for j in range(4):
        name="history_av_tap_%d.json"%j
        raw=(root/name).read_bytes()
        need(result["blocks"][name]==sha(raw))
        z=json.loads(raw)
        g=z["summary"]
        edits.append(counts(z))
        groups.append(g)
        for key in g["shift"]["tests"]:
            if key=="clock_error":continue
            o,t,c=[g[k]["tests"][key]for k in ("odd","shift","clean")]
            a=hist(o[-1])
            b=sub(hist(t[-1]),a)
            need(neat(hist(c[-1]),signs(c)))
            need(nested(a,b,signs(o),signs(t)))
            checked+=1
    ranges={k:pchecks(groups,result,k)for k in result["shift"]["tests"]}
    stages=[["clock_error"],["chance"],["cold"],["carry"],["reset","ewma","level","linear"]]
    opened=True
    need(len(stages)==len(result["stages"]))
    for required,row in zip(stages,result["stages"]):
        need(required==row["tests"]and opened==row["entered"])
        opened=opened and all(result["shift"]["tests"][k]["passes"]for k in required)
        need(opened==row["passed"])
    bounds={k:[sum(q[j][i]for q in edits)for i in (0,1)]for j,k in enumerate(("odd","even","clean"))}
    out=dict(cases=checked,signs_feasible=True,p=ranges,necessary_edit_bounds=bounds,
             grade=sha(grade.read_bytes()),source=sha(Path(__file__).read_bytes()))
    b=(json.dumps(out,indent=1,sort_keys=True)+"\n").encode()
    dest.open("xb").write(b)
    print(dest.name,len(b),sha(b),flush=True)
if __name__=="__main__":audit(*map(Path,sys.argv[1:]))

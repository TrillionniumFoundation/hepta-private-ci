"""Exact projection of active timing sets onto the released anonymous integer totals."""
from pathlib import Path
from fractions import Fraction
import json,hashlib,sys,itertools
def need(q):
    if not q:raise ValueError("timing projection")
def sha(b):return hashlib.sha256(b).hexdigest()
def catalog(pair,single):
    options=set()
    for n in ((1,)if single else (2,3)):
        for S in itertools.combinations((2,3,4),n):
            for d,order in itertools.product(pair,(-1,1)):
                mean=Fraction(order*sum(S),len(S))
                gain=2*(d-abs(d-mean))
                need(gain.denominator==1)
                options.add((int(d==pair[0]),int(order==1 and d in S),int(gain),int(order<0)))
    return sorted(options)
def insert(t,key,lo,hi):
    if key in t:
        a,b=t[key]
        lo=min(a,lo)
        hi=max(b,hi)
    t[key]=lo,hi
def states(rows,count,score,half,cov):
    # For fixed lower-magnitude count, coverage and half-unit gain, retain both extrema.
    previous={(0,0,0):(0,0)}
    for k in range(count):
        left=count-1-k
        current={}
        for (small,hit,value),(lo,hi)in previous.items():
            for c,h,g,opposed in rows:
                x=small+c
                if x>half or k+1-x>half or hit+h>cov:continue
                y=value+g
                if abs(score-y)>8*left:continue
                insert(current,(x,hit+h,y),lo+opposed,hi+opposed)
        previous=current
    return {(a,c):v for (a,c,r),v in previous.items()if r==score}

def project(pair,n,a,h,s,rs,rm):
    need(n%2==0 and 0<=h<=a<=n and 0<=s<=a)
    one=states(catalog(pair,True),s,rs,n//2,h)
    many=states(catalog(pair,False),a-s,rm,n//2,h)
    bounds=[]
    for ((x,c),(lo,hi)),((y,r),(u,v))in itertools.product(one.items(),many.items()):
        if c+r!=h or min(x+y,a-x-y)<0 or max(x+y,a-x-y)>n//2:continue
        bounds.append((x+y,c,lo+u,hi+v))
    need(bounds)
    return dict(low=[min(t[0]for t in bounds),max(t[0]for t in bounds)],
                exact_single=[min(t[1]for t in bounds),max(t[1]for t in bounds)],
                opposite=[min(t[2]for t in bounds),max(t[3]for t in bounds)])
def check():
    cases=groups=0
    for pair in ((1,3),(2,4)):
        for s in range(4):
            tiny={}
            for z in itertools.product(*[catalog(pair,i<s)for i in range(3)]):
                x,h,g,w=zip(*z)
                if max(sum(x),3-sum(x))>2:continue
                key=sum(h),sum(g[:s]),sum(g[s:])
                tiny.setdefault(key,[]).append((sum(x),sum(h[:s]),sum(w)))
                cases+=1
            for (h,rs,rm),items in tiny.items():
                p=project(pair,4,3,h,s,rs,rm)
                need(list(p.values())==[[min(v),max(v)]for v in zip(*items)])
                groups+=1
    return dict(tiny_rows=cases,tiny_totals=groups)
def data(g,k):
    panel=g[k]
    z=panel["audits"]["main"]
    rates=panel["arms"]
    return [panel["n"],z["status"][0],z["covered"],z["single"],
           *(rates[arm][3]for arm in ("cold","single","uniform","main"))]
def group(g,k):
    odd=data(g,"odd")
    v=odd if k=="odd"else [u-w for u,w in zip(data(g,"shift"),odd)]
    n,a,h,s,cold,one,uniform,main=v
    need((cold-one)%256==0 and (one-uniform)%128==0 and abs(main-uniform)<=256*(a-s))
    pair=(1,3)if k=="odd"else(2,4)
    need(cold==n*128*sum(pair))
    result=project(pair,n,a,h,s,(cold-one)//128,(one-uniform)//128)
    return dict(n=n,accepted=a,covered=h,single=s,uncovered=a-h,
                gain_q8=cold-main,uniform_q8=cold-uniform,**result)
def add(rows):
    return {k:[sum(v[k][j]for v in rows)for j in range(2)]if type(val)is list else sum(v[k]for v in rows)
             for k,val in rows[0].items()}
def run(root,grade,out):
    raw=grade.read_bytes()
    z=json.loads(raw)
    need(z["source"]=="690c10a0bd43b7ca7a20a4cd231b0c8f1ad0d8af2d04e3125ad6956e039bedc2")
    panels=[]
    for i in range(4):
        p=root/("history_av_id_%d.json"%i)
        b=p.read_bytes()
        need(sha(b)==z["blocks"][p.name])
        panels.append(json.loads(b)["summary"])
    r={k:add([group(g,k)for g in panels])for k in ("odd","even")}
    r["shift"]=add(list(r.values()))
    for name in ("odd","shift"):
        q=z[name]["audits"]["main"]
        need(r[name]["covered"]==q["covered"] and r[name]["accepted"]==q["status"][0])
        need(r[name]["gain_q8"]==round(z[name]["rates"]["cold"]["error"]*256*r[name]["n"])-round(z[name]["rates"]["main"]["error"]*256*r[name]["n"]))
    report=dict(diagnostic=check(),groups=r,grade=sha(raw),source=sha(Path(__file__).read_bytes()))
    b=(json.dumps(report,indent=1,sort_keys=True)+"\n").encode()
    out.open("xb").write(b)
    print(out.name,len(b),sha(b))
if __name__=="__main__":run(*map(Path,sys.argv[1:]))

"""Offline feasibility of coverage, admitted changes and oracle totals. No individual records."""
import hashlib,json,sys,runpy,itertools
from pathlib import Path
from fractions import Fraction
P=Path(__file__).resolve().parent
def need(b):
    if not b:raise ValueError("identification audit")
def sha(b):return hashlib.sha256(b).hexdigest()
path=P/"history_av_tap_audit.py"
need(sha(path.read_bytes())=="1dd65960ceee2e940304e277dd08adf453b1aed9ab5ebb0f0aa0747507c1611d")
audit=runpy.run_path(str(path))
def sub(a,b):
    out=[x-y for x,y in zip(a,b)]
    need(min(out)>=0)
    return out
def triples(cap,n):
    for i in range(max(0,n-cap[1]-cap[2]),min(cap[0],n)+1):
        for j in range(max(0,n-i-cap[2]),min(cap[1],n-i)+1):
            yield (i,j,n-i-j)
def plus(x,y):return [a+b for a,b in zip(x,y)]
def feasible(mat,oracle,admitted,covered,changed_covered,disagree):
    # Row and column labels are negative, tied and positive. A third label is the oracle output.
    diag=[mat[i][i]for i in range(3)]
    off=sub(list(map(sum,mat)),diag)
    need(sum(oracle)==sum(diag)+sum(off))
    limits=set()
    for hit_off in triples(off,changed_covered):
        for hit_diag in triples(diag,covered-changed_covered):
            hit=plus(hit_off,hit_diag)
            if any(x>y for x,y in zip(hit,oracle)):continue
            capacity=sub(oracle,hit)
            extra=admitted-sum(off)-sum(hit_diag)
            for reserve in triples(sub(diag,hit_diag),extra):
                # All changed outcomes have been admitted. The remaining capacity is unrestricted.
                unknown=plus(sub(off,hit_off),reserve)
                matched=sum(unknown)-disagree
                cap=list(map(min,unknown,capacity))
                ok=False
                for correct in triples(cap,matched):
                    row=sub(unknown,correct)
                    col=sub(capacity,correct)
                    if sum(row)<=sum(col) and all(v<=sum(col)-u for v,u in zip(row,col)):
                        ok=True
                        break
                if ok:
                    lo=hit_off[2]+max(0,hit_off[1]-mat[1][2])
                    hi=hit_off[2]+min(hit_off[1],mat[1][0])
                    limits.update(range(lo,hi+1))
                    break
    need(limits)
    return dict(repairs=[min(limits),max(limits)],regressions=[changed_covered-max(limits),changed_covered-min(limits)])
def certificate(g,panel):
    def quantities(k):
        item=g[k];a=item["audits"]["main"]
        return item["tests"]["cold"][-1],a["oracle"],[a["status"][0],a["covered"],a["covered_changes"],a["disagrees"]]
    if panel=="even":
        m,o,v=quantities("shift")
        p,q,r=quantities("odd")
        m,o,v=[sub(x,y)for x,y in zip(m,p)],sub(o,q),sub(v,r)
    else:
        m,o,v=quantities(panel)
    return feasible(m,o,*v)
def diagnostic():
    possible=[(m,b,o,a,c)for m,b,o in itertools.product(range(3),repeat=3)
              for a,c in ((0,0),(1,0),(1,1))if (a or m==b)and (not c or m==o)]
    table={}
    count=0
    for batch in itertools.combinations_with_replacement(possible,3):
        z=[0]*9
        o=[0]*3
        v=[0]*4
        wins=0
        for r,b,t,a,c in batch:
            z[3*r+b]+=1
            o[t]+=1
            v[0]+=a
            v[1]+=c
            v[2]+=c*int(r!=b)
            v[3]+=a*int(r!=t)
            wins+=c*int(r>b)
        table.setdefault(tuple(z+o+v),set()).add(wins)
        count+=1
    for k,z in table.items():
        r=feasible([k[i:i+3]for i in (0,3,6)],k[9:12],*k[12:])
        need(r["repairs"]==[min(z),max(z)])
        need(r["regressions"]==[k[14]-max(z),k[14]-min(z)])
    return dict(arrangements=count,distinct=len(table),nontrivial=sum(len(x)>1 for x in table.values()))

def aggregation(groups,z):
    checks=0
    for g in groups:
        for key in g["shift"]["tests"]:
            if key=="mae":continue
            o,s,c,d=[g[k]["tests"][key]for k in ("odd","shift","clean","drift")]
            h,f=audit["hist"],audit["signs"]
            a=h(o[4])
            b=sub(h(s[4]),a)
            need(audit["neat"](h(c[4]),f(c))and audit["nested"](a,tuple(b),f(o),f(s)))
            checks+=1
            # The clean authority labels are repeated exactly 8 times in the switch case.
            if key in ("cold","chance"):
                need(list(map(sum,zip(*d[4])))==[8*v for v in list(map(sum,zip(*c[4])))])
    ranges={}
    for key in groups[0]["shift"]["tests"]:
        items=[g["shift"]["tests"][key]for g in groups]
        w,l=[sum(v[j]for v in items)for j in (1,2)]
        p=audit["tail"](w,l)
        r=z["shift"]["tests"][key]
        need(Fraction(r["p"])==p and w==r["up"]and l==r["down"])
        need((p<=Fraction(1,20)and items[0][0]+items[1][0]>0 and items[2][0]+items[3][0]>0)==r["predicate"])
        omit=[audit["tail"](w-row[1],l-row[2])for row in items]
        ranges[key]=dict(p=str(p),omit_low=str(min(omit)),omit_high=str(max(omit)))
    stage=[["cold"],["chance"],["mae"],["previous","support","query"],["reset","ewma","level","linear"]]
    eligible=True
    need(len(stage)==len(z["stages"]))
    for keys,r in zip(stage,z["stages"]):
        need(eligible==r["entered"]and keys==r["tests"])
        eligible=eligible and all(z["shift"]["tests"][k]["predicate"]for k in keys)
        need(eligible==r["passed"])
    return checks,ranges
def run(source,grade,dest):
    raw=grade.read_bytes()
    z=json.loads(raw)
    need(z["source"]=="690c10a0bd43b7ca7a20a4cd231b0c8f1ad0d8af2d04e3125ad6956e039bedc2")
    groups=[]
    for j in range(4):
        p=source/("history_av_id_%d.json"%j)
        b=p.read_bytes()
        need(z["blocks"][p.name]==sha(b))
        groups.append(json.loads(b)["summary"])
    checks,p=aggregation(groups,z)
    bound={}
    for kind in ("odd","even","shift"):
        rows=[certificate(g,kind)for g in groups]
        bound[kind]={k:[sum(r[k][j]for r in rows)for j in (0,1)]for k in ("repairs","regressions")}
    for k in ("repairs","regressions"):
        need(bound["shift"][k][0]<=bound["odd"][k][0]+bound["even"][k][0])
        need(bound["shift"][k][1]>=bound["odd"][k][1]+bound["even"][k][1])
    out=dict(grade=sha(raw),source=sha(Path(__file__).read_bytes()),checks=checks,
             signed=p,covered_changes=bound,diagnostic=diagnostic())
    b=(json.dumps(out,sort_keys=True,indent=1)+"\n").encode()
    dest.open("xb").write(b)
    print(dest.name,len(b),sha(b))
if __name__=="__main__":run(*map(Path,sys.argv[1:]))

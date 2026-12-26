"""Audit every mixture knot from a direct corner expansion and independently selected scenario extrema."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import mass
from ..student_teacher_masks import verify as prior

HERE,G,S,W,check=mass.HERE,prior.G,prior.S,prior.W,prior.check
N=256+mass.HISTORY


def label(j):
    if j<256:
        return f"M{j}"
    return f"T{j-1861}"


def at(line,p):
    a,b=line[:2]
    return a*p.denominator+b*p.numerator


def knot(lines,p):
    best=max(range(len(lines)),key=lambda j:at(lines[j],p))
    return best,at(lines[best],p)


def reconstruct(paths,proof,prices,curves):
    jobs=prior.read("renewal","results")["methods"]["exact"]["records"]
    fees=prior.read("pilot","price")
    base=prior.read("masks","prior")
    count=0
    for price,rates in prices.items():
        b,c,k=base["prices"][price]
        fixed=-((-(Q(26*b,k)+Q(64*c,100))*W)//10**6)
        step=Q(c,100)*Q(fees["extra_choice"])
        report=Q(145*b,48*10**6)+Q(c,100)*Q(fees["tree"])
        for (old,new,t),payoffs in zip(paths,rates["values"],strict=True):
            name=old+"_to_"+new
            moments=jobs[name]["rows"][t][10:13]
            low,_=prior.corners([Q(proof[old])-step,Q(proof[new])-step,-report],moments)
            row=curves[name][min(t,7)]
            payoffs.extend(min(low*x,low*y)-fixed for x,y in row)
            check(len(payoffs)==N)
            count+=len(payoffs)
    return count


def first(lines,domain):
    found=[]
    for i in domain:
        z=prior.threshold(lines[i])
        if z=="all":
            return ["all",label(i)]
        if z:
            found.append((Q(z),i))
    if found:
        p,i=min(found)
        return [str(p),label(i)]


def validate(paths,values,wide,record):
    yes=[]
    no=[]
    for j,(start,_,cut) in enumerate(paths):
        inside=start in ("sizes","independent") and (cut<=32 if wide else cut==32)
        (yes if inside else no).append(j)
    lines=[prior.line(yes,no,column) for column in zip(*values,strict=True)]
    blob=json.dumps(lines,separators=(",",":")).encode()
    check(sha256(blob).hexdigest()==record["lines"])
    check(record["masks"]==first(lines,range(256)))
    check(record["thresholds"]==first(lines,range(256,N)))
    check(record["first"]==first(lines,range(N)))
    for tag,item in record["survey"].items():
        p=Q(int(tag),100)
        key,val=knot(lines,p)
        sub,base=knot(lines[:256],p)
        end,score=knot(lines[256:],p)
        check((item["policy"],item["mask"],item["threshold"])==(label(key),label(sub),label(256+end)))
        for name,pay in (("worst",val),("base",base),("threshold_score",score)):
            check(item[name]==pay//(p.denominator*64*G))
    bound={label(i):i for i in range(N)}
    coords=[]
    for a,name in record["knots"]:
        p=Q(a)
        i,top=knot(lines,p)
        check(name==label(i) and record["winning"][name]==lines[i])
        coords.append((p,top))
    pp=[x for x,y in coords]
    check(pp[0]==0 and pp[-1]==1 and pp==sorted(set(pp)))
    verified=0
    pairs={}
    for left,right,winner,id_ in zip(coords[:-1],coords[1:],record["segments"],record["paired"],strict=True):
        k=bound[winner]
        z=lines[k]
        check(record["winning"][winner]==z)
        # A linear function maximized at both endpoints attains the entire segment.
        check(all(at(z,x)==y for x,y in (left,right)))
        check(not any(item[:2]==z[:2] for item in lines[:k]))
        if id_ is not None:
            a,b=id_
            check(a in yes and b in no)
            if (a,b) not in pairs:
                pairs[a,b]=[(y,x-y) for x,y in zip(values[a],values[b],strict=True)]
            dual=pairs[a,b]
            check(all(max(at(row,x) for row in dual)==y for x,y in (left,right)))
            verified+=1
    return dict(segments=len(coords)-1,dual=verified)


def run(raw):
    path=(HERE/"selection.json").read_bytes()
    selection=json.loads(path)
    check(all(sha256((HERE/f).read_bytes()).hexdigest()==z for f,z in selection["files"].items()))
    check(selection["summary_grid"]==S and selection["coefficient_grid"]==64*W)
    base=prior.read("masks","prior")
    paths,prices,_=prior.table("prior",base)
    curves=mass.pieces(raw,prior.read("reserve","mass"))
    n=reconstruct(paths,base["proof"],prices,curves)
    check(n==selection["expected"]==6232200)
    outcomes={}
    for key,bill in prices.items():
        rows=bill["values"]
        outcomes[key]={tag:validate(paths,rows,tag=="early",row)
                       for tag,row in selection["results"][key].items()}
        print(key,outcomes[key],file=sys.stderr,flush=True)
    return dict(source=sha256(path).hexdigest(),count=n,results=outcomes)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).read_bytes()),sort_keys=True,indent=2))

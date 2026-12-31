"""Independent forward DP at depth 0. Test every selected address and refinement."""
from pathlib import Path
from collections import defaultdict
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r9_shift import c,need,sha,source,TEST,LOCK
from r9_recover import f,j,a
def advance(x,y,o,t,law):
    _,n,p,h,sw=law
    u=8 if t in sw else (h if t else 0)
    b=p if o else 20-p
    return ((8-u)*x+u*y)*(20-b),(u*x+(8-u)*y)*b
def head(law):
    n=law[1]
    prev={(0,0,None):(1,1)}
    for t in range(n-16):
        rows=defaultdict(lambda:[0,0])
        for (cc,g,last),(u,v)in prev.items():
            for bit in (0,1):
                x,y=advance(u,v,bit,t,law)
                z=g+int(last!=None and last!=bit) if n==64 else g+int(bit and t>=n-32)
                point=(cc+int(bit and t<48),z,bit if n==64 else None)
                row=rows[point]
                row[0]+=x;row[1]+=y
        prev=rows
    P=defaultdict(lambda:[0,0])
    for (cc,g,_),(u,v)in prev.items():
        if n==64:
            center=g-cc*(48-cc)//24
            g=sum(center>=i for i in (-1,1,3))
        row=P[cc,g]
        row[0]+=u;row[1]+=v
    need(sum(map(sum,P.values()))==2*160**(n-16),'prefix sum')
    return P
def independent(law,old,new,picks):
    n=law[1]
    k=7 if n==64 else 4
    P=head(law)
    groups=defaultdict(list)
    for i in picks:
        s,z=divmod(i,1<<k)
        headcode,h=divmod(s,17-k)
        groups[h,z].append((divmod(headcode,4 if n==64 else 17),i))
    T=defaultdict(lambda:[[0]*8,[0]*8])
    words=0
    for w in range(65536):
        key=((w>>k).bit_count(),w%(1<<k))
        if new[w]<0 or key not in groups:continue
        slot=6 if not new[w]else 4 if not old[w]else 0 if old[w]<0 else 2
        words+=1
        for i in range(2):
            x,y=1-i,i
            for b in range(16):
                x,y=advance(x,y,w>>(15-b)&1,n-16+b,law)
            T[key][i][slot]+=x
            T[key][i][slot+1]+=y
    Y={}
    for key,entries in groups.items():
        M=T[key]
        for pair,i in entries:
            x,y=P[pair]
            Y[i]=[x*l+y*r for l,r in zip(*M)]
    return Y,words
def main():
    _,old,new=c.p.cases()[0]
    short=a.parts(old,new,0)
    deep=a.parts(old,new,16)
    signs=[z.boxes()[0]for z in (old,new)]
    ids=source()['picks']
    info=[]
    for law in f.TRIALS+TEST:
        picks=ids[f.NAMES.index(law[1])]
        first=j.compute(law,short,picks)
        second=j.compute(law,deep,picks)
        other,words=independent(law,*signs,picks)
        need(other==first,'independent cells')
        changed=0
        for i,u in first.items():
            v=second[i]
            changed+=int(u!=v)
            need(all(x<=y for x,y in zip(u[:4],v[:4])),'joint refinement')
            for s in (0,1):
                x=sum(u[s:6:2]);y=sum(v[s:6:2])
                need(0<=y-x<=u[s+6]-v[s+6],'refinement mass')
        print(law[0],len(first),changed,file=sys.stderr,flush=True)
        info.append(dict(name=law[0],addresses=len(first),changed=changed,words=words,
             coarse=sha(json.dumps(first,sort_keys=True).encode()),
             refined=sha(json.dumps(second,sort_keys=True).encode())))
    return dict(lock=LOCK,total=sum(z['addresses']for z in info),results=info)
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))

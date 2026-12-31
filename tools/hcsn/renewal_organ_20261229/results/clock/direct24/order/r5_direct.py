"""Exact direct write and same-port oracle bounds. Only finite laws, no learned parameters."""
from pathlib import Path
from fractions import Fraction as F
import json,sys,hashlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r4_exact as r
import r4_verify as check
MODES=(0,1,2,4)
MIX=(20,640,2,10)
PENALTY=5
WIDTH=4
def group(c,d):
    j=d-c*(48-c)//24
    return (int(j>=-1)+int(j>=1)+int(j>=3))
def shrink(P):
    z={}
    for (c,d),(x,y)in P.items():
        key=c,group(c,d)
        a,b=z.get(key,(0,0))
        z[key]=(x+a,y+b)
    return z
def add(out,key,a,b):
    v=out.setdefault(key,[0]*4)
    v[0]+=a[0];v[1]+=a[1];v[2]+=b[0];v[3]+=b[1]
def suffix(law,bits=WIDTH):
    _,n,p,h,sw=law
    assert n==64
    cls,unused=r.boxes()
    G,U,A={},{},{}
    def go(t,w,a,b):
        if t==64:
            key=(w.bit_count(),w&((1<<bits)-1))
            if not cls[w]:add(U,key,a,b)
            if cls[w]>0:add(G,key,a,b)
            add(A,key,a,b)
            return
        k=8 if t in sw else h
        for s in (0,1):go(t+1,2*w+s,r.advance(a,s,p,k),r.advance(b,s,p,k))
    go(48,0,(1,0),(0,1))
    assert 2*sum(map(sum,G.values()))+sum(map(sum,U.values()))==sum(map(sum,A.values()))==2*r.H**16
    return G,U,A
def cells(law,full=False):
    return (r.prefix(law) if full else shrink(r.prefix(law))),*suffix(law)
def refinements(law,w=6):
    _,n,p,h,sw=law
    assert n==64 and all(j>=48 for j in sw)
    heads=r.prefix(law,w)
    _,unknown=r.boxes()
    coeff={}
    for u,vec in unknown.items():
        a,b=(1,0),(0,1)
        for j in range(16):
            k=8 if 48+j in sw else h
            s=(u>>(15-j))&1
            a=r.advance(a,s,p,k);b=r.advance(b,s,p,k)
        coeff[u]=a,b
    L=[]
    for e in range(1<<w):
        G,U={},{}
        for u,vec in unknown.items():
            for j in range(w):
                vec=r.back(vec,(e>>j)&1)
            flag=r.decide(vec)
            if flag<0:continue
            add(G if flag else U,(u.bit_count(),u&15),*coeff[u])
        P={}
        for (k,d,last),v in heads.items():
            for j in range(w-1,-1,-1):
                s=(e>>j)&1
                k+=s;d+=int(s!=last);last=s
                v=r.advance(v,s,p,h)
            a,b=P.get((k,d),(0,0))
            P[k,d]=(a+v[0],b+v[1])
        L.append((shrink(P),G,U))
    assert sum(sum(v)for p,_,_ in L for v in p.values())==2*r.H**48
    return L
def field(X):
    # score = 20*static + 640*Markov + 2*forced + 10*rapid - 5*rapid_damage
    # Four signed terms are repairs minus damage in certain-positive orientation.
    E=set()
    W=bytearray(49*4*17*2)
    for a in X[0][0]:
        for b in X[0][1]:
            v=0
            for (P,G,U,T),m in zip(X,MIX):
                repaired,damaged=r.contribution(P[a],G[b])
                v+=m*(repaired-damaged)
            if v>PENALTY*damaged:
                c,d=a;q,z=b
                E.add((a,b))
                W[2*((4*c+d)*17+q)+(z>>3)] |= 1<<(z&7)
    return E,bytes(W)
def field_text(raw):
    o=dict(bits=WIDTH,components=list(MODES),mix=list(MIX),loss_rapid=PENALTY,
           nbytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),u8_hex=raw.hex())
    return (json.dumps(o,indent=1,sort_keys=True)+'\n').encode()
def prior_free(X,answers,weight):
    # No original sign or value. An oracle may use the exact joint law in every bin.
    A,B=X[:2]
    assert A[0].keys()==B[0].keys() and A[3].keys()==B[3].keys()
    mass=0
    for k in A[0]:
        for j in A[3]:
            a,b=r.contribution(A[0][k],A[3][j])
            c,d=r.contribution(B[0][k],B[3][j])
            mass+=max(a+weight*c,b+weight*d)
    lo=answers[0]['old'][0]+weight*answers[1]['old'][0]
    return (F(mass,2*r.DEN)-lo-F(1,20))/weight
def prove():
    if not __debug__:raise ValueError('assertions required')
    X=[cells(r.LAWS[i])for i in MODES]
    E,W=field(X)
    ans=[]
    for j,law in enumerate(r.LAWS):
        if j in MODES:
            a=r.refined(X[MODES.index(j)][:3],refinements(law),E)
        else:a=r.degree(law,r.certificate(law),frozenset())
        ans.append(a)
    for j,a in enumerate(ans):
        print(j,check.score(a),file=sys.stderr,flush=True)
        assert a['net'][0]>(F(1,20) if j in (0,3)else F(0))
        assert a['conditional'][1]<F(1,50)
    ctrl=prior_free(X,ans,35)
    assert ctrl<ans[1]['net'][0]
    proof=dict(ordered=[a[0] for a in r.LAWS],table_bits=len(E),table_sha256=hashlib.sha256(W).hexdigest(),
               scores_1e9=list(map(check.score,ans)),prior_free_slope=35,
               prior_free_markov_upper_1e9=check.out((ctrl,ctrl))[1],
               prior_free_exact=str(ctrl))
    return ans,proof,W
if __name__=='__main__':
    _,proof,W=prove()
    if '--write' in sys.argv:
        (HERE/'r5_weights.json').open('xb').write(field_text(W))
    assert (HERE/'r5_weights.json').read_bytes()==field_text(W)
    print(json.dumps(proof,sort_keys=True,indent=1))

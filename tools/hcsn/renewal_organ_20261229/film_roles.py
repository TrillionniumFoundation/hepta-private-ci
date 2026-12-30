"""Compile manual Vanilla train roles to prototype weights, no answer data."""
from pathlib import Path
import sys,re,json
from functools import lru_cache
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_graph import check,P
from mq_facts import digest
import mq_synapse as pulse
import mq_synapse_load as loader
import numpy as np

LEX={
'A':'actor actors acted acting acts actress actresses play played plays starring starred star stars cast casts appear appears appeared appearing performance performers',
'D':'direct directed directing director directors directs direction filmmaker filmmakers',
'W':'write wrote written writing writes writer writers author authors screenwriter screenwriters script screenplay scriptwriter scriptwriters',
'F':'film films movie movies cinema motion picture pictures',
'Y':'when year years released release releases date dates premiered premiere produced',
'G':'genre genres type types sort sorts kind kinds category categories classification classify',
'L':'language languages speak spoken speaking talk',
'T':'words topics topic tags terms about describe describes described describing descriptions',
'V':'popular votes vote popularity famous fame popularity',
'R':'good great bad rate rated ratings rating opinion reviews review think considered score',
'B':'together same also both sharing share shared shares other common jointly co',
'Q':'who whom whose',
'K':'which what',
'X':'[]'}
SYN={token:name for name,tokens in LEX.items() for token in tokens.split()}
def tokenize(t):
    return tuple(re.findall(r'\[\]|[a-z0-9]+',t.lower()))
def features(t):
    raw=tokenize(t)
    words=tuple(SYN.get(x,x) for x in raw)
    seq=tuple(SYN[x] for x in raw if x in SYN)
    role=tuple(x for x in seq if x not in ('K','Q','F'))
    return (frozenset(raw),frozenset(words),frozenset(zip(('^',)+words,words+('$',))),
            frozenset((i,t) for i,t in enumerate(role)),frozenset(zip(('^',)+seq,seq+('$',))),raw,seq,role)
def dice(a,b):
    n=len(a)+len(b)
    return 62*len(a&b)//n if n else 0
def masks(q,e):
    return (dice(q[1],e[1]) | (128 if q[5]==e[5] else 0),
            dice(q[2],e[2]) | (128 if q[6]==e[6] else 0),
            dice(q[3],e[3]) | (128 if q[7]==e[7] else 0),dice(q[4],e[4]))
def readout(a,D,reset):
    x=pulse.seq(a)*np.float32(4)
    x=x/np.sqrt((x*x).sum(-1,keepdims=True)/1024+np.float32(1e-6))
    z=x@D['drive.weight'][:,:32].T+D['drive.bias']
    check((x@D['gate.weight'][:,:32].T+D['gate.bias']>100).all(),'gate')
    b=t=np.full((len(a),41),.5,dtype='f4')
    for j in range(5):
        if reset:b=t=np.full_like(b,.5)
        b,t=pulse.step(b,t,z[:,j])
    return (6*(b-.375)@D['output'])*np.float32(24**-.5)

class Roles:
    def __init__(self,templates,schedule,wire):
        programs=[]
        for line in schedule.splitlines():
            i,*row=line.split()
            check(int(i)==len(programs),'index')
            programs.extend(row)
        check(len(templates)==len(programs)==521 and len(set(programs))==49,'size')
        check(all(1<=len(t)<=3 and all(x in P for x in t) for t in programs),'program')
        self.exact=dict(zip(templates,programs,strict=True))
        self.rows=[(features(x),y) for x,y in self.exact.items()]
        self.W=loader.decode(wire,1024)
        self.cache={}
        self.peak=0.
    def score(self,need):
        missing=sorted(set(need)-self.cache.keys())
        for i in range(0,len(missing),512):
            group=missing[i:i+512]
            a=np.asarray(group,dtype='i8')
            z=readout(a,self.W,False)
            zero=readout(a,self.W,True)
            ideal=pulse.ideal(a)
            self.peak=max(self.peak,float(abs(z-ideal).max()))
            check(np.array_equal(np.rint(z),ideal) and np.all(np.rint(zero)==0),'score')
            for x,u,v in zip(group,z,zero,strict=True):self.cache[x]=(int(round(u)),int(round(v)))
    @lru_cache(maxsize=None)
    def rank(self,form):
        f=features(form)
        w=[masks(f,p) for p,_ in self.rows]
        self.score(w)
        votes={'pulse':{},'bag':{},'reset':{}}
        for x,(p,t) in zip(w,self.rows,strict=True):
            y,z=self.cache[x]
            for arm,val in (('pulse',y),('bag',dice(f[0],p[0])),('reset',z)):
                votes[arm][t]=max(val,votes[arm].get(t,-1))
        return {k:tuple(sorted(v,key=lambda t:(-v[t],t))) for k,v in votes.items()}
    def parse(self,form,allowed):
        res={k:next((t for t in seq if t[0] in allowed),None) for k,seq in self.rank(form).items()}
        res['exact']=self.exact.get(form)
        return res

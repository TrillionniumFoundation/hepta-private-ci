"""Rebuild clock families from scalar columns and cost gates, without reading Rust internals."""
from pathlib import Path
import sys,json,hashlib,itertools,math,functools
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import compile as C
sys.path.insert(0,str(C.BASE))
import qvi as R

PERFECT=[160,96,0,0,0]
PREVIOUS='3a249c5c975aa3fd0f695f82295dad3d5ee14dbc0b5e31a4db0db088ea51a5f5'


def record(file,write,**data):
    raw=(json.dumps(dict(data,authority='DENY_ALL',external_actions=0),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    path=ROOT/(file+'.json')
    if write and not path.exists():
        with path.open('xb') as output:
            output.write(raw)
    C.need(path.read_bytes()==raw)
    h=C.digest(raw)
    print(file,len(raw),h,flush=True)
    return h


@functools.lru_cache(2048)
def column(parts):
    lower=upper=(-.25,R.deposit(-.25),[0.]*8,0.)
    total=0.
    count=0
    for value,steps in parts:
        for i in range(steps):
            x=2*value+.02*R.sign(i,0) if value else 0.
            upper=R.evolve(upper,30*(lower[0]+.25))
            lower=R.evolve(lower,x)
            total+=5*(upper[0]+.25)
            count+=1
    mean=R.quant(total/count)
    last=R.quant(5*(upper[0]+.25))
    z=math.trunc((4*last-9*mean)/2)
    if abs(z)>R.Q:
        return None
    return max(-4096,min(4096,48*((z+2048)//4096)))


def population(parts,goal='b'):
    # Four possible histories determine the four independent cells by bit slicing.
    lookup={}
    for u,v in itertools.product((-1,1),repeat=2):
        code={'a':u,'b':v,'other':-v,'blank':0}
        lookup[u,v]=column(tuple((code[c],m) for c,m in (*parts,('blank',1)) if m))
    out=[0]*5
    for a,b in itertools.product(range(16),repeat=2):
        target={'a':a,'b':b,'other':b^15}[goal]
        h=[lookup[R.sign(a,i),R.sign(b,i)] for i in range(4)]
        if None in h:
            out[3 if target<10 else 4]+=1
            continue
        outputs=[c for c in range(10) if sum(R.sign(c,i)*value for i,value in enumerate(h))>=3*4096]
        if target<10:
            out[0]+=int(outputs==[target])
            out[2]+=int(not outputs)
        else:
            out[1]+=int(not outputs)
    return out


def gate(rows):
    length=0
    while length<len(rows) and rows[length]==PERFECT:
        length+=1
    result={}
    for ttl in (0,7,11,23,63,127):
        granted=rows[:ttl+1]
        stale=rows[ttl+1:]
        result[str(ttl)]=dict(allowed_queries=len(granted)*256,expired_queries=len(stale)*256,
            available_exact=sum(x[0] for x in granted),valid_not_correct=sum(160-x[0] for x in granted),
            valid_unread=sum(x[2]+x[3] for x in granted),
            invalid_not_rejected=sum(96-x[1]-x[4] for x in granted),
            expired_still_exact=sum(x[0] for x in stale),
            out_of_profile=sum(x[3]+x[4] for x in granted))
    return dict(inclusive_max=length-1,noncontiguous=[j for j,v in enumerate(rows) if j>=length and v==PERFECT],
                ttl=result)


def verify(output,write=False):
    origin=C.prior()
    pinned=('elapsed.rs','compile.py','clock.py','replay.py','PROTOCOL_ZH.md')
    seal=record('LOCK',write,parent=C.SOURCE,initial_source_hash=PREVIOUS,
                files={k:C.digest((ROOT/k).read_bytes()) for k in pinned})
    C.need(output['authority']=='DENY_ALL' and output['external_actions']==0)
    C.need(output['runtime']==origin['runtime'] and output['queries']==128*256)
    C.need(output['forward_pairs']==5*256 and output['snapshot_pairs']==output['explicit_zero_updates']==256)
    x=('a',12)
    y=('b',12)
    tag='blank'
    C.need(len(output['physical'])==len(output['event'])==128)
    for i,v in enumerate(output['physical']):
        C.need(v==population([x,y,(tag,i)]))
        C.need(output['event'][i]==PERFECT)
    for m,trial in zip(output['offsets'],output['phase'],strict=True):
        C.need(trial==[population([(tag,m),x,y]),population([x,(tag,m),y]),PERFECT])
    for m,trial in zip(output['widths'],output['duration'],strict=True):
        C.need(trial==[population([('a',m),('b',m)]),population([('a',m),y]),population([x,('b',m)])])
    for m,trial in zip(output['foreign'],output['interference'],strict=True):
        series=[x,y,('other',m)]
        C.need(trial==[population(series),population([x,y,(tag,m)]),PERFECT,population(series,'other')])
    C.need(output['journal']==[population([x,y,x]),population([y]),population([x],'a'),PERFECT])
    return record('RESULTS',write,lock=seal,run=output,physical_gates=gate(output['physical']),
                  event_gates=gate(output['event']))


if __name__=='__main__':
    verify(json.loads((ROOT/'RESULTS.json').read_bytes())['run'])

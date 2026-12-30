"""An active request is pinned to one exact command head across a concurrent publication."""
from runtime import BASE,Store,Native,ensure,digest
from replay import raw,records
from proof import physical_score,factors
from dataclasses import dataclass
import numpy as np
import sys,tempfile,json
@dataclass(frozen=True)
class View:
    lane:int
    serial:int
    weights:bytes
    words:tuple
def bind(store,k,lane):
    snapshot=store.snapshot(lane)
    head=np.frombuffer(snapshot.raw,'<f4').reshape(16,128)
    scores=physical_score(factors(2048,30,16),head)
    ensure(np.isfinite(scores).all() and abs(scores).min()>.9)
    commands=tuple(sum(int(v>0)<<i for i,v in enumerate(column)) for column in scores.T)
    ensure(commands==k.read(snapshot))
    return View(lane,snapshot.serial,snapshot.raw,commands)
def run(view,x,position=0,feature=-1,*,cut=7,other=None):
    # A deliberately incorrect splice may read an unreachable node or return an impossible certificate.
    idx=1
    path=[]
    seen=set()
    for h in range(7):
        live=view if h<cut else other
        w=live.words[idx]
        if w==0:return 'unreachable',path
        if w&16384:
            return ((w>>9)&15 if w&8192 else None),path
        if h==6:return 'overrun',path
        t=(w>>(4*int(bool(w&256))))&15
        if t==15:return 'unreachable',path
        y=int((x<=t)^(position==h+1 or (t==feature and t not in seen)))
        seen.add(t)
        path.append((t,y))
        idx=2*idx+y
def case(i):return (i%16,i//16 if i<112 else 0,i//16-7 if i>=112 else -1)
def panel(before,after):
    clocks=[]
    example=None
    for cut in range(1,6):
        stats=dict(cut=cut,started=0,changed=0,wrong=0,wrong_after_guard=0,invalid=0,guard_rejected=0,
                   lost_correct=0,extra_calls=0)
        for i in range(352):
            x,j,t=case(i)
            prior=run(before,x,j,t)
            fresh=run(after,x,j,t)
            assert prior[0] in (x,None) and fresh[0] in (x,None)
            if len(prior[1])<=cut:continue
            stats['started']+=1
            # Pinned view retains its old bytes, including after the store has issued a different generation.
            assert run(before,x,j,t,cut=cut,other=before)==prior
            answer,path=run(before,x,j,t,cut=cut,other=after)
            feasible={z for z in range(16) if sum(int((z<=q)!=y) for q,y in path)<=1}
            assert x in feasible
            unbound=answer not in (x,None) and type(answer)==int
            invalid=type(answer)==str
            guard=type(answer)==int and feasible!={answer}
            stats['wrong']+=int(unbound)
            stats['wrong_after_guard']+=int(unbound and not guard)
            stats['invalid']+=int(invalid)
            stats['guard_rejected']+=int(guard)
            stats['lost_correct']+=int(prior[0]==x and (answer!=x or guard))
            stats['changed']+=int((answer,path)!=prior)
            stats['extra_calls']+=int(len(path)>len(prior[1]))
            if unbound and example==None:
                example=dict(cut=cut,x=x,position=j,feature=t,old=prior,new=fresh,splice=(answer,path),
                             after_guard=None)
        assert stats['wrong_after_guard']==0
        clocks.append(stats)
    return dict(cuts=clocks,example=example)
def experiment(k):
    r=records()
    init=raw(r['initial'])
    store=Store(k,init,init)
    before=[bind(store,k,i) for i in range(2)]
    for i,key in enumerate(('s5','dual')):
        # Use archived command transitions, never inject a target floating head.
        commands=r['reports'][key]['meta']['tokens']
        def cmd(code):
            tag=code>>20
            z=code&((1<<20)-1)
            if tag==0:return 0
            if tag==2:return 16639 if z==32 else 24831+512*(z%16)+32768*(z//16)
            used=z>>4
            t=z&15
            if used>>t&1:return 256+16*t+next(x for x in range(15) if not used>>x&1)
            return t+16*next((x for x in range(15) if used>>x&1),15)
        patch=tuple(a^cmd(c) for a,c in zip(before[i].words,commands))
        traced=store.edit(i,store.snapshot(i),patch,2048)
        assert traced.current.raw==raw(r['reports'][key]['bank'])
    after=[bind(store,k,i) for i in range(2)]
    summary=dict(cases=0,accepted=0,calls=0)
    for i in range(352):
        lane=int(i>=112)
        x,j,t=case(i)
        answer,path=run(after[lane],x,j,t)
        assert answer in (x,None)
        summary['cases']+=1
        summary['accepted']+=int(answer==x)
        summary['calls']+=len(path)
    assert (summary['accepted'],summary['calls'])==(137,2006)
    return dict(physical=summary,legacy=panel(before[0],after[0]),second=panel(before[1],after[1]))
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=BASE) as w:
        report=experiment(Native(sys.argv[1],w))
        print(report)
        with (BASE/'SESSIONS.json').open('x') as f:json.dump(report,f,sort_keys=True,separators=(',',':'))

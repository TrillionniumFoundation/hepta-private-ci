"""First phase. Never parse the action side. Write private predictions; seal hashes."""
from pathlib import Path
import json,hashlib,sys,collections
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import scan_machine as m
from scan_hia import Engine,check
from scan_fetch import sha
from scan_project import project

RAW='71b4a46eef7d30ebefe04292434a4ebd63a2a79f003bec12aa5de8f3fbe3d584'
INPUT='b5ee66d33e3da19d9c981b5045ac2feed9a0bf15a6b33517710bd073004219fc'
SOURCE='f93432c9c89f4f065d28589bae3c091a5a190e42807cc678f478bc9ab0500c20'
PROGRAM='c994cf6d85af67c16f4c9a307edfd2e47b267d909c5a9c9785880710aac5f9c9'


def grammar():
    """Independent symbolic enumeration. No learned choices and no corpus rows."""
    raw={}
    for v in range(1,6):
        action=(v,)if v!=5 else ()
        if action:raw[(v,)]=action
        for side,t in ((6,5),(7,6)):
            raw[(v,side)]=(t,)+action
            raw[(v,8,side)]=(t,t)+action
            raw[(v,9,side)]=((t,)+action)*4
    sub={x+r:y*k for x,y in raw.items()for r,k in (((),1),((10,),2),((11,),3))}
    all_terms=dict(sub)
    for x,u in sub.items():
        for y,v in sub.items():
            all_terms[x+(12,)+y]=u+v
            all_terms[x+(13,)+y]=v+u
    return {x+(0,):y for x,y in all_terms.items()}


def rows():
    b=(ROOT/'scan_events.jsonl').read_bytes()
    check(sha(b)==INPUT,'events')
    return [tuple(json.loads(s))for s in b.splitlines()]


def packed(table):
    return tuple(int(z)for z in np.packbits(table>0,axis=1,bitorder='big').copy().view('>u2').ravel())


def table_count(t):
    active={0:1}
    totals=[]
    for k in range(10):
        nxt=collections.Counter()
        for s,count in active.items():
            for event in range(16):
                row=t[s*16+event]
                if row[5]:nxt[row[0]]+=count
        totals.append(int(nxt.get(30,0)))
        active=nxt
    return totals


def robustness(engine,w,commands,legal):
    decoded=m.decode_table(w)
    states=packed(w)
    rng=np.random.default_rng(202612300034)
    report=collections.Counter()
    for _ in range(2500):
        x=list(commands[int(rng.integers(len(commands)))])
        j=int(rng.integers(len(x)));event=int(rng.integers(16))
        for z in (x[:j]+x[j+1:],x[:j]+[event]+x[j+1:],x[:j]+[event]+x[j:]):
            target=legal.get(tuple(z))
            traced=[]
            a=m.replay(z,decoded.__getitem__,traced)
            b=engine.run([states[i]for i in traced])if len(z)<=10 else None
            check(a==target and b==target,'mutation')
            report['invalid'if target is None else 'valid']+=1
    bad=((0,),(5,10,0),(1,0,0),(1,12,0),(1,9,0),(1,),(9,6,0),(8,0),(1,6,7,0),
         (5,11,0),(1,13,2,12,3,0),(15,0),(14,0),(),(16,0),(-1,0),(1.0,0))
    for x in bad:check(m.run(x)is None,'invalid input')
    aa=states[1]
    eos=states[16]
    malformed=([0],[aa],[aa,eos,eos],[aa,0],[1<<16],[aa,eos&~1],[aa,eos&~56],
               [aa|(7<<8),eos],[aa|(3<<6),eos],[aa]*11,[1<<64],[aa,65535])
    for seq in malformed:check(engine.run(seq)is None,'unsafe packet')
    # A structurally valid but substituted signal is not detectable without trusted state/row binding.
    altered=engine.run([states[2],eos])
    check(altered is not None and engine.run([aa,eos])!=altered,'semantic substitution')
    checks=0
    for fn,args in [('step',(0,aa)),('step',(0,0)),('finish',(0,)),('item',(0,0))]:
        check(engine.public(engine.program,fn,list(args))['result']==engine(fn,*args),'public VM')
        checks+=1
    return dict(random=dict(report),malformed_packets=len(malformed),invalid_events=len(bad),
                public_cross=checks,valid_substitution_escapes=1)


def payload(vals):
    return b''.join((json.dumps(v,separators=(',',':'))+'\n').encode()for v in vals)


def keep(path,value,repeat):
    if repeat:check(path.read_bytes()==value,'replay '+path.name)
    else:
        with path.open('xb')as f:f.write(value)


def predict(deps,repeat=False):
    project()
    words=rows()
    w=m.weights()
    check(sha(w.tobytes())==RAW and sha((ROOT/'scan_machine.py').read_bytes())==SOURCE,'weights')
    d=m.decode_table(w)
    bits=packed(w)
    legal=grammar()
    tally=table_count(d)
    check(set(words)==set(legal)and len(words)==len(legal)==sum(tally)==20910,'language')
    used=collections.Counter()
    signals=[]
    direct=[]
    for x in words:
        trace=[]
        y=m.replay(x,d.__getitem__,trace)
        check(y==legal[x],'enumeration')
        used.update(trace)
        direct.append(y)
        signals.append([bits[i]for i in trace])
    check(direct==m.streams(words,lambda addrs:w[addrs]),'stream')
    print(len(words),len(used),sum(used.values()),tally,flush=True)
    engine=Engine(deps)
    check(engine.program.sha256==PROGRAM,'program')
    hia=[engine.run(b)for b in signals]
    check(hia==direct,'executor disagreement')
    hia_stats=engine.details()
    print('HIA',hia_stats,flush=True)
    controls={'direct':direct,'hia':hia}
    for key in ('no_after','no_repeat','no_around','reset'):
        t=w.copy()
        if key=='no_after':t[13::16]=t[12::16]
        elif key=='no_repeat':
            for e in (10,11):t[e::16,10:13]=(-1,-1,1)
        elif key=='no_around':
            for s in (4,12):
                for e in (6,7):t[16*s+e,10:13]=(-1,-1,1)
        elif key=='reset':t=np.tile(w[:16],(32,1))
        controls[key]=m.batch(words,t)
    rawmap={1:1,2:2,3:3,4:4,6:5,7:6}
    controls['literal']=[tuple(rawmap[e]for e in x if e in rawmap)for x in words]
    private=ROOT/'private_outputs'
    private.mkdir(exist_ok=True)
    pred={}
    for name,v in controls.items():
        raw=payload(v)
        keep(private/(name+'.jsonl'),raw,repeat)
        pred[name]=sha(raw)
    result=dict(weights=RAW,source=SOURCE,inputs=INPUT,n=len(words),files=pred,
                codes=sha((ROOT/'scan_predict.py').read_bytes()),plan=sha((ROOT/'SCAN_PLAN_ZH.md').read_bytes()),
                hia=hia_stats,per_length=tally,addresses=len(used),events=sum(used.values()),
                reach=int((w[:,-1]>0).sum()),longest=max(map(len,direct)),total_actions=sum(map(len,direct)),
                checks=robustness(engine,w,words,legal))
    return result


if __name__=='__main__':
    repeat='--check'in sys.argv
    result=predict(Path(sys.argv[1]).resolve(),repeat)
    b=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode()
    keep(ROOT/'scan_predictions.json',b,repeat)
    print('sealed',sha(b),result['checks'],flush=True)

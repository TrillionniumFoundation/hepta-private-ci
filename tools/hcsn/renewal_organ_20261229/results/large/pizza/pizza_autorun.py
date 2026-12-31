"""Three isolated stages. This module reads no reference annotations or generator metadata."""
from pathlib import Path
import hashlib,sys,json
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pizza_machine as m
import pizza_autolex as a
import pizza_scope as s

PLAN='a18842f16b04e5fa667f135b7b235a0d44f113b88eba5a801615e7189d098e21'
INPUT='491e82a76998497fb3ea4d9109467af0ce1f494dc5a2d910151ae64f216d1950'
def sha(b):return hashlib.sha256(b).hexdigest()
def pack(x):return (json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n').encode()
def write(target,x):
    raw=pack(x)
    with target.open('xb')as f:f.write(raw)
    return sha(raw)
def read(file,digest):
    b=file.read_bytes()
    if sha(b)!=digest:raise ValueError(file.name+' pin')
    return json.loads(b)
def verify(d):
    src=Path(__file__).resolve().parent
    pins=read(src/'pizza_auto_plan.json',PLAN)
    if pins.pop('scope_w')!=sha(s.weights().tobytes())or pins.pop('scope_lex')!=m.lex_digest(s.lexicon()):raise ValueError('engine')
    for n,h in pins.items():
        if sha((src/n).read_bytes())!=h:raise ValueError('plan pin')
    return read(d/'pizza_auto_inputs.json',INPUT)

def adapt(d):
    pins=verify(d)
    old=read(d/'blind/protected.json',pins['protected'])
    obs=read(d/'blind/observe.json',pins['observe'])
    models=a.fit(obs,old)
    rev=a.fit(list(reversed(obs))+obs[:37],list(reversed(old)))
    f=models['guard']
    rows=[[list(q),[[k,sorted(ws)]for k,ws in sorted(z.items())]]for q,z in f.anchors.items()]
    private=d/'blindresult'
    private.mkdir()
    route={arm:p.edits for arm,p in models.items()}
    digest={arm:p.fingerprint() for arm,p in models.items()}
    if digest!={arm:p.fingerprint()for arm,p in rev.items()}:raise ValueError('permutation or duplicate')
    manifest=dict(plan=PLAN,inputs=INPUT,driver=sha(Path(__file__).read_bytes()),anchors=len(rows),status=Counter(f.reason.values()),
        sizes={arm:len(p.edits)for arm,p in models.items()},fp=digest,
        private=write(private/'patch.json',dict(anchors=rows,edits=route,reason=f.reason)),
        localbytes=len(pack(rows)),nvalues=sum(len(v)for z in f.anchors.values()for v in z.values()),
        routebytes=len(pack(route['guard'])),order_and_duplicates=True)
    print(write(d/'pizza_autofit.json',manifest))

def unpack(d,lock):
    fit=read(d/'pizza_autofit.json',lock)
    if sha(Path(__file__).read_bytes())!=fit['driver']:raise ValueError('driver changed')
    z=read(d/'blindresult/patch.json',fit['private'])
    lex=s.lexicon()
    anchors={tuple(q):{k:set(v)for k,v in rows}for q,rows in z['anchors']}
    models={k:a.Patch(lex,anchors,v,z['reason'])for k,v in z['edits'].items()}
    if {arm:p.fingerprint()for arm,p in models.items()}!=fit['fp']:raise ValueError('snapshot')
    return models

def transactions(models,batch,goal):
    parent=models['base']
    trial=a.Patch(parent.lex,parent.anchors,{},parent.reason)
    arms={'guard':trial}
    rows=sorted(models['guard'].edits.items())
    if len(rows)<2:return dict(unavailable=True)
    left,right=dict(rows[::2]),dict(rows[1::2])
    rejects=[]
    def bad(name,fn):
        before=trial.ticket()
        try:fn()
        except ValueError:
            if trial.ticket()!=before:raise RuntimeError('non-atomic rejection')
            rejects.append(name);return
        raise RuntimeError('accepted '+name)
    def result():return sha(pack(a.predict(arms,batch)))
    at0=trial.ticket();base=result()
    t1=trial.commit(at0,left)
    one=result()
    bad('stale',lambda:trial.commit(at0,right))
    bad('duplicate',lambda:trial.commit(trial.ticket(),left))
    bad('known',lambda:trial.commit(trial.ticket(),{'two':4}))
    bad('opcode',lambda:trial.commit(trial.ticket(),{'zzaqq':15}))
    t2=trial.commit(trial.ticket(),right)
    two=result()
    bad('wrong_tip',lambda:trial.undo(t1))
    bad('partial',lambda:trial.undo((t2[0],t2[1],{})))
    trial.undo(t2)
    if result()!=one:raise RuntimeError('one')
    trial.undo(t1)
    if result()!=base or trial.fingerprint()!=at0[1]:raise RuntimeError('base')
    bad('rollback_replay',lambda:trial.undo(t1))
    bad('ABA',lambda:trial.commit(at0,left))
    b=trial.commit(trial.ticket(),right)
    other=result()
    c=trial.commit(trial.ticket(),left)
    if result()!=two or two!=sha(pack(goal)):raise RuntimeError('noncommuting union')
    trial.undo(c);trial.undo(b)
    if result()!=base:raise RuntimeError('reverse')
    return dict(n=len(batch),left=len(left),right=len(right),distinct_outputs=len({base,one,two,other}),
                epoch=trial.generation,restore=True,failed_closed=rejects,order_independent=True)
def forecast(d,lock,deps):
    pins=verify(d)
    models=unpack(d,lock)
    old=read(d/'blind/protected.json',pins['protected'])
    x=read(d/'blind/query.json',pins['query'])
    receipt=dict(port=sha(s.weights().tobytes()),fit=lock,inputs=INPUT,outputs={})
    xs=x+old;expected=None;cache={}
    for arm,patch in models.items():
        batch=patch.rows(xs,arm in ('guard','local'))
        W=s.weights()
        y=s.streams(batch,lambda z:W[z])
        if arm=='guard':
            import pizza_hia
            h=pizza_hia.Engine(deps)
            eq=pizza_hia.batch(h,batch,W)
            if eq!=y:raise ValueError('HIA mismatch')
            receipt['hia']=dict(identical=len(y),steps=h.steps,calls=h.calls)
            expected=y
        events=[[[k,' '.join(v)] for k,v in row]if row else []for row in batch]
        receipt['outputs'][arm]=write(d/'blindresult'/(arm+'.json'),[events,y])
        cache[arm]=y
    receipt['transactions']=transactions(models,xs,expected)
    if cache['base'][len(x):]!=cache['guard'][len(x):]or cache['base'][len(x):]!=cache['protected'][len(x):]:
        raise ValueError('unprotected old outputs')
    print(write(d/'pizza_autoseal.json',receipt))
if __name__=='__main__':
    stage,d,*args=sys.argv[1:]
    if stage=='adapt':adapt(Path(d))
    elif stage=='predict':forecast(Path(d),*args)
    else:raise ValueError('stage')

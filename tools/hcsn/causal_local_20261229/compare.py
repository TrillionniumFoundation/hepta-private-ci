"""Conditional field application, matched controls, rollback and transfer."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from batches import verify, model, contract as c, FREEZE, HERE
from field import Field, digest_array
from lexicon import encode

Q = model.Q
TOL = 2e-5


def run_scores(y,lens,op):
    # Replay the pinned post-affine dynamics. Validate the unedited output
    # against model.readout, then reuse HIA with different preactivations.
    b = np.full((len(y),8),3*Q//8,np.int64)
    a = np.full((len(y),8),22*Q//64,np.int64)
    traces = []
    for t,pair in enumerate(y.astype(np.float64).transpose(1,0,2)):
        q=tuple(model.word(v) for v in model.law(pair[:,:8],pair[:,8:]))
        b,a=op(q,b,a,-1,t)
        traces.append((64*(a/Q)-22)/6)
    return model.combine(np.stack(traces,axis=1),lens)


def metrics(a,mask):
    if not np.any(mask):
        return {'n':0}
    v = np.max(np.abs(a[mask]),axis=-1)
    return dict(n=len(v),max_abs=float(v.max()),mean_max_abs=float(v.mean()),
                above_2e_5=int(np.count_nonzero(v>TOL)))


def key_score(h,w):
    return (h.reshape(-1,h.shape[-1])@w.T).reshape(*h.shape[:2],len(w))


def local_rbf(h,anchors,old,delta):
    # Compact Wendland profile. Half the distance between prototypes prevents
    # overlapping open balls; all singletons lie outside all open supports.
    v = h.astype(np.float64)
    distances = np.linalg.norm(anchors[:,None,:]-anchors[None,:,:],axis=-1)
    np.fill_diagonal(distances,np.inf)
    guard = np.linalg.norm(anchors[:,None,:]-old[None,:,:],axis=-1).min(axis=1)
    radius = np.minimum(guard,distances.min(axis=1)/2)
    model.check(np.all(radius>0),'collapsed prototype')
    out = np.zeros((*h.shape[:2],len(delta[0])),np.float64)
    for j,anchor in enumerate(anchors):
        r=np.linalg.norm(v-anchor,axis=-1)/radius[j]
        phi=np.maximum(1.-r,0)**4*(1.+4*r)
        out += phi[...,None]*delta[j]
    return out.astype('f'),radius



def rollback(field,operations,raw,slots,lens,op):
    first = operations[:3]
    replace = first+[operations[3]]
    third = field.apply(raw, slots, first)
    fourth = field.apply(raw, slots, replace)
    model.check(np.array_equal(third[slots!=0],fourth[slots!=0]),'supersession drift')
    remove = replace+[field.patch(1,None)]
    direct = [replace[3],replace[2]]
    fifth = field.apply(raw, slots, remove)
    model.check(fifth.tobytes()==field.apply(raw,slots,direct).tobytes(),'revoke drift')
    repeated = [operations[0],operations[3]]*64+first
    third2 = field.apply(raw,slots,repeated)
    model.check(third.tobytes()==third2.tobytes(),'history accumulation')
    cleared = remove+[field.patch(0,None),field.patch(2,None)]
    undo=field.apply(raw, slots, cleared)
    model.check(undo.tobytes()==raw.tobytes(),'bit rollback')
    trace={}
    for name,entries in [('qa',first[:1]),('docs',first[:2]),('proposal',first),
                         ('mixed',replace),('drop_docs',remove),('all_cleared',cleared),
                         ('repeated',repeated),('parent',[])]:
        scores=field.apply(raw,slots,entries)
        z=run_scores(scores,lens,op)
        trace[name]=dict(columns=digest_array(field.materialize(entries)),
                         controls=digest_array(scores),
                         final_f64=model.digest(z), operations=len(entries))
    for a,b in [('repeated','proposal'),('all_cleared','parent')]:
        for k in ('columns','controls','final_f64'):
            model.check(trace[a][k]==trace[b][k],'replay mismatch')
    return trace


def aliases():
    pairs = [
        (['test','did','fail'],['test','didn','t','fail']),
        (['test']+['api']*11+['failed'],['test']+['api']*11+['never','failed']),
        (['test','failed'],['test','never','failed']),
        (['test','failed'],['test','failure']),
        (['test','failed'],['test','does','not','fail']),
    ]
    out=[]
    for x,y in pairs:
        a,b=encode(x),encode(y)
        values=c.slots([a,b])
        out.append(dict(tokens=[x,y],encoded=[a,b],same=a==b,
                        fires=[bool(np.any(q>=0)) for q in values]))
    return out


def semantic(h,w,op,arrays):
    sequences=c.cases()
    lengths=np.array(list(map(len,sequences)))
    slots=c.slots(sequences)
    live = np.arange(h.shape[1])[None,:]<lengths[:,None]
    on=slots>=0
    untouched=~on.any(axis=1)
    late=np.any(on,axis=1)&~on[np.arange(len(h)),lengths-1]
    blocked=np.zeros_like(live)
    focus=np.zeros_like(live)
    for i,seq in enumerate(sequences):
        blocked[i,:len(seq)]=np.maximum.accumulate([v in c.STOP for v in seq])
        focus[i,:len(seq)]=np.array(seq)==c.FOCUS
    raw=key_score(h,w)
    before=run_scores(raw,lengths,op)
    model.check(np.array_equal(before,model.readout(h,w,lengths)),'replay mismatch')
    field=Field(w,'two-rate-control/explicit-prefix-v1',3)
    control=model.targets(c.TARGETS)
    reference=model.targets(c.WEIGHT[c.FOCUS])
    diff=control-reference
    operations=[field.patch(j,v) for j,v in enumerate(diff)]
    operations.append(field.patch(0,model.targets(c.MIX)-reference))
    target_shift=np.zeros_like(raw,dtype=np.float64)
    target_shift[on]=diff[slots[on]]
    desired=raw.astype('d')+target_shift
    anchor=h[32:35,1].astype('d')
    keep=h[:32,0].astype('d')
    desired_prototypes=anchor@w.T+diff
    note={}
    candidates={'unchanged':raw}
    for name,guards in [('global',np.empty((0,h.shape[-1]))),('protected',keep)]:
        try:
            new,stats=model.edit(w,anchor,desired_prototypes,guards,max_norm=2048)
        except ValueError as exc:
            note[name]={'rejected':str(exc)}
            continue
        note[name]=stats
        candidates[name]=key_score(h,new)
        arrays[name+'_weights']=new
    bump,radius=local_rbf(h,anchor,keep,diff)
    candidates['latent_support']=raw+bump
    replace=raw.copy()
    replace[on]=control[slots[on]]
    candidates['replacement']=replace
    candidates['conditional']=field.apply(raw,slots,operations[:3])
    arrays.update(columns=field.materialize(operations[:3]),
                  mixed=field.materialize(operations), scopes=slots, lengths=lengths)
    guard=np.zeros_like(live)
    guard[:32,0]=True
    guard[32:35,1]=True
    report={}
    for name,v in candidates.items():
        delta=v.astype(float)-raw
        z=run_scores(v,lengths,op)
        error=v.astype(float)-desired
        def flips(mask):
            return int(np.count_nonzero(z[mask].argmax(1)!=before[mask].argmax(1)))
        report[name]=dict(anchors=metrics(error,guard&on), novel_trigger=metrics(error,on&~guard),
            off_scope=metrics(delta,live&~on), unprotected=metrics(delta,live&~on&~guard),
            blocked_focus=metrics(delta,live&~on&blocked&focus),
            singleton=metrics(delta,guard&~on), no_trigger_final=metrics(z-before,untouched),
            no_trigger_flips=flips(untouched), affected_flips=flips(~untouched),
            delayed_final=metrics(z-before,late), delayed_flips=flips(late),
            correct_preservation_all_off_scope=bool(v[live&~on].tobytes()==raw[live&~on].tobytes()))
        arrays[name+'_outputs']=z
    return dict(sequences=len(sequences), valid_steps=int(live.sum()),
                widths=list(w.shape),radius=radius.tolist(),kernel_derivative_bound=135/64,
                solvers=note,methods=report,scope_identity=field.owner,
                patches=rollback(field,operations,raw,slots,lengths,op),lexicon=aliases())


def transfer(g,parent,arrays):
    x,slots=c.pred_events()
    on=slots==0
    scores=key_score(g,parent)
    field=Field(parent,'pred/confident-negative-v1',1)
    shift=np.zeros(len(parent),np.float32)
    shift[8]=-1/16
    ledger=[field.patch(0,shift)]
    scoped=field.apply(scores,slots,ledger)
    desired=scores.astype(float)+on[...,None]*shift
    anchor=g[-2,-1][None,:]
    new,stats=model.edit(parent,anchor,anchor.astype(float)@parent.T+shift,
                         np.empty((0,g.shape[-1])),max_norm=1)
    baseline=key_score(g,new)
    arrays.update(pred_columns=field.materialize(ledger),pred_global=new,
                  pred_original=scores,pred_targeted=scoped,pred_baseline=baseline,pred_slots=slots)
    out={}
    for name,v in [('global',baseline),('scoped',scoped)]:
        out[name]=dict(on=metrics(v-desired,on),off=metrics(v-desired,~on),
            other_heads_identical=bool(np.delete(v,8,-1).tobytes()==np.delete(scores,8,-1).tobytes()),
            threshold_pair_delta=(v[-2:,-1,8].astype(float)-scores[-2:,-1,8]).tolist())
    check=field.apply(scores,slots,ledger+[field.patch(0,None)])
    model.check(check.tobytes()==scores.tobytes(),'PRED rollback')
    return dict(scores=out, threshold_pair_confidence=x[-2:,-1,4].tolist(),
                threshold_pair_hidden_distance=float(np.linalg.norm(g[-2,-1]-g[-1,-1])),
                exact_revert=True,global_solver=stats)


def run(cache,out):
    verify()
    receipt=json.loads((cache/'capture.json').read_bytes())
    m,w=model.load_model('0.1B')
    with np.load(cache/'cache.npz',allow_pickle=False) as f:
        h,g=f['h'],f['g']
    model.check(receipt['hidden']==model.digest(h) and receipt['predictive']==model.digest(g)
                and receipt['protocol']==FREEZE and receipt['semantic_head']==model.digest(w)
                and receipt['parent_head']==model.digest(m.head),'stale cached keys')
    out.mkdir(exist_ok=False,parents=True)
    arrays={}
    with TemporaryDirectory() as folder:
        op=model.Native(folder)
        res=semantic(h,w,op,arrays)
        other=transfer(g,m.head,arrays)
        info=dict(capture=receipt,semantic=res,transfer=other,replay_native=op.report)
    with (out/'fields.npz').open('xb') as f:
        np.savez_compressed(f,**arrays)
    info['files']={p.name:model.sha(p) for p in [HERE/'batches.py',HERE/'compare.py',out/'fields.npz']}
    model.save(out/'results.json',info)
    print(json.dumps({k:[r['novel_trigger']['max_abs'],r['unprotected']['above_2e_5'],
                         r['no_trigger_flips']] for k,r in res['methods'].items()}))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('scratch',type=Path)
    ap.add_argument('destination',type=Path)
    args=ap.parse_args()
    run(args.scratch,args.destination)

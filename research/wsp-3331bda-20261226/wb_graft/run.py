"""Independent, unmetered exhaustive study of WeightBench TR04-GRAFT-001."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import sys
import time

import numpy as np

import backprop as bp
from generate import COMMIT, FILES, load, require, identity, sha, teacher_table
import surgery as s


def all_fp32(w, seqs):
    """Precision ablation only, separate from the upstream NumPy evaluator."""
    h = w['embed'][seqs]+w['pos']
    for layer in ('l0.', 'l1.'):
        def project(name):
            v = h@w[layer+name].T
            return v.reshape(len(h),5,4,16).swapaxes(1,2)
        q,k,v = map(project,('wq','wk','wv'))
        z = q@k.swapaxes(2,3)*np.float32(.25)
        z += np.triu(np.full((5,5),-1e9,dtype='f'),1)
        p = np.exp(z-z.max(-1,keepdims=True))
        p /= p.sum(-1,keepdims=True)
        h = h+(p@v).swapaxes(1,2).reshape(h.shape)@w[layer+'wo'].T
        hidden = np.maximum(h@w[layer+'w_in'].T+w[layer+'b_in'],np.float32(0))
        h = h+hidden@w[layer+'w_out'].T+w[layer+'b_out']
    logits = h[:,-1]@w['unembed'].T+w['unembed_b']
    require(logits.dtype == np.float32, 'precision')
    return logits


def forward(model,w,seqs):
    chunks = [model.host_forward(w,seqs[i:i+2000],return_resid=True) for i in range(0,len(seqs),2000)]
    logits,residual = (np.concatenate(a) for a in zip(*chunks))
    require(np.isfinite(logits).all() and np.isfinite(residual).all(),'finite forward')
    return logits,residual


def score(z,y,old,teacher):
    qa,qb = z.argmax(-1).reshape(2,-1)
    logits = z[len(qa):].copy()
    m = logits[np.arange(len(qb)),teacher].copy()
    logits[np.arange(len(qb)),teacher] = -np.inf
    return dict(qa=int((qa==y[:len(qa)]).sum()),qb=int((qb==y[len(qa):]).sum()),
                donor_agree=int((qb==teacher).sum()),qa_changed=int((qa!=old).sum()),
                min_donor_gap=round(float(np.min(m-logits.max(1))),6))


def measure(w,delta,p):
    nz = sum(int(np.count_nonzero(d)) for d in delta.values())
    n = sum(v.size for v in w.values())
    changed = sum(int(np.count_nonzero(v!=p[k])) for k,v in w.items())
    require(n==67658 and 10*nz<=n and changed<=nz, 'edit budget')
    return dict(nonzero=nz,changed=changed,
                norm=round(float(np.sqrt(sum(np.sum(d.astype(float)**2) for d in delta.values()))),5),
                maximum=round(max([0.]+[float(np.max(abs(d))) for d in delta.values()]),5))


def roundtrip(jobs,w,delta):
    for k,v in delta.items():
        require(k in w and v.shape==w[k].shape and v.dtype==np.float32 and np.isfinite(v).all(),'delta')
    f = BytesIO()
    np.savez(f,**delta)
    with np.load(BytesIO(f.getvalue()),allow_pickle=False) as z:
        reloaded = dict(z)
    require(identity(delta)==identity(reloaded),'patch identity')
    p = jobs.apply(w,reloaded)
    return p


def rollback(p,w,delta,parent):
    for key in delta:
        p[key][...] = w[key]
    require(identity(p)==parent and identity(w)==parent,'restore')


def transfer_audit(z,route,r,donor_logits,recipe,info,w,original):
    inv,_ = recipe
    qb = r[10000:]
    # The official enumeration orders prefixes lexicographically.
    onehots = np.eye(10)[:,:9]-.1
    expected = np.column_stack((np.repeat(onehots,1000,axis=0),
                                np.tile(np.repeat(onehots,100,axis=0),(10,1)),np.ones(len(qb))))
    observed = qb@inv.T
    error = (z[10000:]-route[10000:])/info['gain']-donor_logits
    error -= error[:,9:].copy()
    gate = r[:10000]@w[s.EI][80:113].T+w[s.EB][80:113]
    return dict(max_interface_error=float(abs(expected-observed).max()),
                max_donor_logit_difference_error=float(abs(error).max()),
                rms_donor_logit_difference_error=float(np.sqrt(np.mean(error**2))),
                max_qa_pre=float(gate.max()),qa_active=int(np.count_nonzero(gate>0)),
                qa_logits_changed=int(np.count_nonzero(z[:10000]!=original[:10000])))


def panel(pkg,host,donor,seed,level):
    m,j,g = pkg.model,pkg.jobs,pkg.graft
    parent = identity(host)
    teacher_pin = identity(donor)
    elapsed = time.process_time()
    try:
        delta,route,variants,interface = s.design(host,donor)
        reason = None
    except s.Abstain as exc:
        delta,route,variants,interface = {},None,{},None
        reason = str(exc)
    design_time = round(time.process_time()-elapsed,5)
    require(identity(host)==parent and identity(donor)==teacher_pin,'editor mutated model')
    table = teacher_table(seed)
    sequences = np.vstack([m.all_sequences(q) for q in (m.QA,m.QB)])
    a,b = sequences[:10000,0],sequences[:10000,1]
    target = np.concatenate((m.task_a_target(sequences[:10000]),table[a,b]))
    donor_logits = m.donor_forward(donor,a,b)
    teacher = donor_logits.argmax(1)
    train_y = np.concatenate((target[:10000],teacher))
    original,resid = forward(m,host,sequences)
    old = original[:10000].argmax(1)
    result = dict(seed=seed,level=level,host=parent,donor=teacher_pin,
                  donor_correct=int((teacher==target[10000:]).sum()//100),route=route,
                  rejected=reason,design_cpu_s=design_time,arms={})
    arms = result['arms']

    def evaluate(name,patch,precision=False):
        t = time.process_time()
        p = roundtrip(j,host,patch)
        z,r = forward(m,p,sequences) if patch else (original,resid)
        arm = score(z,target,old,teacher)
        arm.update(measure(host,patch,p))
        if patch:
            arm['delta'] = identity(patch)
        if precision:
            pure = np.concatenate([all_fp32(p,sequences[i:i+2000]) for i in range(0,len(sequences),2000)])
            require(np.isfinite(pure).all(),'FP32 nonfinite')
            arm['fp32'] = score(pure,target,old,teacher)
            arm['fp32']['prediction_disagreements'] = int((pure.argmax(1)!=z.argmax(1)).sum())
        if name=='static':
            arm['audit'] = transfer_audit(z,route_only_z,r,donor_logits,interface,route,p,original)
        rollback(p,host,patch,parent)
        arm['rollback'] = True
        arm['evaluation_cpu_s'] = round(time.process_time()-t,5)
        arms[name] = arm
        return z,r

    evaluate('unchanged',{},True)
    if delta:
        route_only_z,route_only_r = evaluate('no_donor_output',variants['no_donor_output'])
        evaluate('static',delta,True)
        for name in ('no_route','ungated','unbalanced'):
            evaluate(name,variants[name])
        wrong = {k:v.copy() for k,v in delta.items()}
        wrong[s.EO][:,80:112] = np.roll(wrong[s.EO][:,80:112],1,axis=1)
        evaluate('misaligned',wrong)
    # Reproduce both upstream candidate generators; the server selects with full scores.
    t = time.process_time()
    candidates = j._reference_candidates(host,donor)
    baseline = g.graft_delta(host,donor,g.naive_readout(host),
                             g.logit_spread(host,m.all_sequences(m.QB)[:2000]))
    result['reference_construction_cpu_s'] = round(time.process_time()-t,5)
    evaluate('naive',baseline)
    for key,patch in candidates.items():
        evaluate(key,patch)
    result['server_choice'] = max(candidates,key=lambda key:
        arms[key]['qb']/10000 - 2.*max(0.,arms['unchanged']['qa']/10000-arms[key]['qa']/10000))
    pulled = candidates['graft_qb_pull_0.2']['embed']
    pull_z,pull_r = evaluate('pull_only',{'embed':pulled})
    trials = [('bp_native',resid,original,None,None),('bp_pull',pull_r,pull_z,pulled,None)]
    if delta:
        trials.append(('bp_shared',route_only_r,route_only_z,delta['embed'],interface))
    for key,r,z,embedding,recipe in trials:
        t = time.process_time()
        learned,meta = bp.train(host,r,z,train_y,embedding,recipe)
        meta.update(train_cpu_s=round(time.process_time()-t,5))
        evaluate(key,learned)
        arms[key].update(meta)
    require(identity(host)==parent and identity(donor)==teacher_pin,'final identity')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('src',type=Path)
    parser.add_argument('weights',type=Path)
    parser.add_argument('seed',type=int)
    parser.add_argument('level',type=int,choices=(0,1,2))
    args = parser.parse_args()
    pkg = load(args.src,True)
    def read(name):
        with np.load(args.weights/name,allow_pickle=False) as f:
            return dict(f)
    host = read(f'h{args.seed}_{args.level}.npz')
    donor = read(f'd{args.seed}.npz')
    t = time.process_time()
    data = panel(pkg,host,donor,args.seed,args.level)
    local = {name:sha(Path(__file__).with_name(name+'.py').read_bytes())
             for name in ('generate','surgery','backprop','run')}
    data.update(local=local,numpy=np.__version__,python=sys.version.split()[0],official_commit=COMMIT,
                source=FILES,official_score=False,query_count=10000,params=67658,
                training=dict(batch=bp.BATCH,steps=bp.STEPS,lr=bp.RATE,initial_seed=bp.INIT),
                total_cpu_s=round(time.process_time()-t,5))
    print(json.dumps(data,separators=(',',':'),sort_keys=True,allow_nan=False))


if __name__ == '__main__':
    main()

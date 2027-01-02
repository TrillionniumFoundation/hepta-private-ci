"""Independent post-result saved readback; no fitting or candidate selection."""
import argparse, hashlib, json, math, time
from pathlib import Path
import numpy as np

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def read(p):
    with np.load(p,allow_pickle=False) as f:
        return {k:f[k].copy() for k in f.files}

def kernel(x,z,w):
    return np.array([[math.exp(-math.fsum((float(a)-float(b))**2
        for a,b in zip(row,c))/(2*w)) for c in z] for row in x])

def metrics(z,y):
    nll=[]
    for row,label in zip(z,y):
        m=float(max(row))
        nll.append(math.log(math.fsum(math.exp(float(v)-m) for v in row))+m-float(row[label]))
    return {"correct":int(np.sum(z.argmax(axis=1)==y)),"rows":len(y),"mean_nll":math.fsum(nll)/len(nll)}

def run(s,r):
    started=time.perf_counter();s,r=Path(s),Path(r)
    freeze=json.loads((s/'FREEZE.json').read_text())
    for name,value in freeze['files'].items():
        if sha(s/name)!=value:raise ValueError("frozen source/input mismatch "+name)
    f=read(s/'input/frozen_data.npz');pixels=read(s/'input/pixels.npz')
    parent=read(s/'input/same_gates_softmax.npz');obs=read(r/'observations.npz')
    report=json.loads((r/'result.json').read_text());checks={};details={}
    labels=f['train_labels'];ty=f['test_labels'];coeff=parent['coefficients'].T
    x=np.concatenate([pixels['train'],pixels['test']])
    b=kernel(x,f['centers'],2.);old=(b/b.sum(axis=1)[:,None])@coeff
    old_train,old_test=old[:len(labels)],old[len(labels):]
    edits=np.flatnonzero(old_train.argmax(axis=1)!=labels)[:20];edit_set=set(map(int,edits))
    protected=np.array([i for c in range(10) for i in [int(j) for j in np.flatnonzero(labels==c) if int(j) not in edit_set][:16]])
    checks['training_only_selection']=bool(np.array_equal(edits,obs['edit_train_rows']) and np.array_equal(protected,obs['protected_train_rows']))
    checks['labels']=bool(np.array_equal(labels,obs['train_labels']) and np.array_equal(ty,obs['test_labels']))
    checks['parent_logits']=bool(max(np.max(np.abs(old_train-obs['old_train_logits'])),np.max(np.abs(old_test-obs['old_test_logits'])))<1e-10)
    target=obs['target_logits'];errors=[]
    for i,z in zip(edits,target):
        y=int(labels[i]);before=old_train[i];rivals=np.arange(len(z))!=y
        lam=before[rivals]-z[rivals];slack=z[y]-z[rivals]-1.
        errors.extend([max(0.,-float(min(lam))),max(0.,-float(min(slack))),abs(float(z[y]-before[y]-math.fsum(lam))),float(np.max(np.abs(lam*slack)))])
    checks['projection_kkt']=max(errors)<1e-10;details['projection_kkt_max']=max(errors)
    old_correct=old_test.argmax(axis=1)==ty
    for dtype in ['float64','float32']:
        p=r/('candidate_'+dtype+'.npz');a=read(p);declared=report['results'][dtype]
        checks[dtype+'_artifact_hash']=sha(p)==declared['payload_sha256']
        checks[dtype+'_dtype']=all(v.dtype==np.dtype(dtype) for v in a.values())
        base=kernel(x,a['base_centers'],float(a['width']))
        base_value=(base/base.sum(axis=1)[:,None])@a['base_coefficients'].astype(float)
        delta=(kernel(x,a['numerator_centers'],float(a['width']))@a['numerator_coefficients'].astype(float))/base.sum(axis=1)[:,None]
        full=base_value+delta;train,test=full[:len(labels)],full[len(labels):]
        current=test.argmax(axis=1)==ty
        v={'train':metrics(train,labels),'test':metrics(test,ty),
           'protected_delta_max':float(np.max(np.abs(delta[protected]))),
           'target_residual_max':float(np.max(np.abs(train[edits]-target))),
           'new_correct':int(np.sum(current & ~old_correct)),'lost_correct':int(np.sum(old_correct & ~current))}
        masks=np.ones((len(edits),10),bool);masks[np.arange(len(edits)),labels[edits]]=False
        v['minimum_margin']=float(np.min(train[edits,labels[edits]]-np.where(masks,train[edits],-np.inf).max(axis=1)))
        checks[dtype+'_metrics']=all(v[k]['correct']==declared[k]['correct'] and abs(v[k]['mean_nll']-declared[k]['mean_nll'])<2e-12 for k in ['train','test'])
        checks[dtype+'_new_lost']=v['new_correct']==declared['test_previously_wrong_now_correct'] and v['lost_correct']==declared['test_previously_correct_now_wrong']
        if dtype=='float64':
            checks['F64_saved_observations']=bool(max(np.max(np.abs(train-obs['candidate_train_logits'])),np.max(np.abs(test-obs['candidate_test_logits'])))<1e-10)
        details[dtype]=v
    details['protected_old_gate_singular_values']=np.linalg.svd(b[protected]/b[protected].sum(axis=1)[:,None],compute_uv=False).tolist()
    for name,value in freeze['files'].items():
        if sha(s/name)!=value:raise ValueError("inputs changed")
    return {'schema':'hepta.direct-edit.independent-readback.recovery-v3','checks':checks,'all_checks_passed':all(checks.values()),
            'diagnostics':details,'source_sha256':sha(__file__),'result_sha256':sha(r/'result.json'),
            'implementation_timing':'post-result reconstruction; v2 omitted the nonconstant heat denominator and its failed receipt is retained',
            'scope':'no fitting, no native F32 accumulation; independent scalar Gaussian, metrics, KKT and saved-byte readback',
            'scientific_training_runs':0,'wall_seconds':time.perf_counter()-started}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source-dir',required=True);p.add_argument('--result-dir',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    if Path(a.output).exists():raise FileExistsError(a.output)
    result=run(a.source_dir,a.result_dir)
    with open(a.output,'x') as h:json.dump(result,h,indent=2,allow_nan=False);h.write('\n')
    print(json.dumps(result,indent=2))

    import sys
    sys.exit(0 if result['all_checks_passed'] else 1)

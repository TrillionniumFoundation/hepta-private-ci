"""Reconstruct the raw ridge development arm from the train portion alone."""
from pathlib import Path
import hashlib, io, sys, json, zipfile, itertools
import numpy as np
D=Path(__file__).resolve().parent
channels=['body_acc_x','body_acc_y','body_acc_z','body_gyro_x','body_gyro_y','body_gyro_z','total_acc_x','total_acc_y','total_acc_z']
def digest(b):return hashlib.sha256(b).hexdigest()
def need(ok,why):
    if not ok:raise ValueError(why)
def metrics(a,y,g,t,ref):
    pred=np.argmax(a,axis=1)
    m=np.bincount(6*y+pred,minlength=36).reshape(6,6)
    hits=pred==y
    by={str(k):float(hits[g==k].mean())for k in np.unique(g)}
    q=np.array(a,dtype='float64')/t
    ce=(np.logaddexp.reduce(q,axis=1)-q[np.arange(len(y)),y]).mean()
    need(np.array_equal(m,ref['confusion_matrix'])and by==ref['subjects'],'confusion')
    z=[float(hits.mean()),float(np.mean(m.diagonal()/m.sum(1))),float(ce),float(np.mean(list(by.values())))]
    need(max(abs(d-ref[k])for d,k in zip(z,['accuracy','balanced_accuracy','cross_entropy','subject_macro_accuracy']))<1e-12,'metrics')
    return dict(hits=int(hits.sum()),accuracy=z[0],ce=z[2],balanced=z[1],subject_macro=z[3])

def read(p):return json.loads(p.read_bytes())
def checkpoint(d,r):
    p=d/r['path']
    need(p.stat().st_size==r['bytes']and digest(p.read_bytes())==r['sha256'],'checkpoint')
    return p
def inspect(d,m,p,vlabel,vperson,suite):
    f=d/'TRAIN.json'
    r=read(f)
    if r['status']!='complete':return dict(status=r['status'])
    arm,seed=r['arm'],r['seed']
    need(d.name==arm+'_seed'+str(seed)and r['protocol']==p and r['source']==suite['source'],'identity')
    need(r['profile']['device']=='cpu'and r['source_unchanged'] is True and r['test_opened']is False,'training')
    need(r['used_splits']=={k:m['splits'][k]for k in ['train','validation']},'use')
    ridge=arm.endswith('ridge')
    frozen=ridge or arm=='hcsn_frozen_head'
    n=len(p['ridge_lambdas'])if ridge else p['optimizer']['epochs']
    steps=0 if ridge else ((5646+127)//128)*n
    need(r['optimizer_attempts']==r['optimizer_steps']==r['readout_backward_steps']==steps and r['body_backward_steps']==(0 if frozen else steps),'budgets')
    need(r['linear_solves']==r['linear_solve_attempts']==(n if ridge else 0),'solutions')
    need(len(r['candidates'])==n,'number')
    v=d/'validation_outputs.npz'
    need(digest(v.read_bytes())==r['validation_outputs_sha256'],'validation')
    outcomes=[]
    with np.load(v,allow_pickle=False)as z:
        y=z['validation_labels']
        g=z['validation_subjects']
        need(np.array_equal(y,vlabel)and np.array_equal(g,vperson),'validation split')
        for i,entry in enumerate(r['candidates']):
            need(i==entry['index'] and entry['checkpoint']['path']=='candidate_%02d.npz'%i,'entry')
            checkpoint(d,entry['checkpoint'])
            outcomes.append(metrics(z['validation_logits_'+str(i)],y,g,1.,entry['validation']))
        best=max(range(n),key=lambda i:(outcomes[i]['hits'],-outcomes[i]['ce'],-i))
        need(best==r['selected']['candidate']and r['candidates'][best]['checkpoint']==r['selected']['checkpoint'],'best')
        logits=z['selected_validation_logits']
        dev=float(np.max(np.abs(logits-z['validation_logits_'+str(best)])))
        need(np.allclose(logits,z['validation_logits_'+str(best)],rtol=2e-4,atol=2e-5),'reload')
        need(p['temperature_grid']==[i['temperature']for i in r['calibration']],'temps')
        temps={e['temperature']:metrics(logits,y,g,e['temperature'],e['validation'])for e in r['calibration']}
        t=min(temps,key=lambda k:temps[k]['ce'])
        need(t==r['selected_temperature'],'temperature')
        by=[int((logits[g==s].argmax(1)==y[g==s]).sum())for s in np.unique(g)]
    start=checkpoint(d,r['initial_checkpoint'])
    end=checkpoint(d,r['selected']['checkpoint'])
    changed={'body':0,'head':0}
    with np.load(start,allow_pickle=False)as a,np.load(end,allow_pickle=False)as b:
        need(set(a.files)==set(b.files),'layout')
        for k in a.files:
            u,w=a[k],b[k]
            need(u.shape==w.shape and u.dtype==w.dtype==np.float32 and np.isfinite(u).all()and np.isfinite(w).all(),'array')
            delta=w.astype('float64')-u
            count=int(np.count_nonzero(delta))
            changed[k.split('.')[0]]+=count
            if k.startswith('body.'):
                ref=r['selected_body_changes'][k]
                need(count==ref['changed_elements'] and abs(np.max(np.abs(delta))-ref['maximum_change'])<1e-10,'changes')
    need(not frozen or changed['body']==0,'frozen')
    return dict(status='complete',train_sha256=digest(f.read_bytes()),best=best,temperature=t,
      total_seconds=r['total_wall_seconds'],candidates=n,steps=steps,body_steps=r['body_backward_steps'],solutions=r['linear_solves'],
      selected=r['selected']['checkpoint'],parameter_counts=r['parameters'],changed=changed,
      saved_validation_sha256=r['validation_outputs_sha256'],max_reload_error=dev,
      raw=outcomes[best],calibrated=temps[t],by_subject=by,candidate_hits=[c['hits']for c in outcomes])
def main(root):
    d=root/'run'
    m=read(root/'data/DATA.json')
    p=read(d/'fits/hcsn_full_seed0/TRAIN.json')['protocol']
    suite=read(d/'SUITE.json')
    need(suite['device']=='cpu' and len(suite['order'])==21,'suite')
    need(digest((root/'data/DATA.json').read_bytes())==suite['data_manifest_sha256'],'identity')
    v=root/'data/validation.npz'
    need(digest(v.read_bytes())==m['splits']['validation']['sha256'],'validation hash')
    with np.load(v,allow_pickle=False)as z:
        y,g=z['labels'],z['subjects']
    need(len(y)==len(g)==1706 and np.unique(g).tolist()==p['validation_subjects_from_official_train'],'validation labels')
    results={}
    for item in suite['order']:
        name=item['arm']+'_seed'+str(item['seed'])
        f=d/'fits'/name
        results[name]=inspect(f,m,p,y,g,suite) if (f/'TRAIN.json').is_file()else dict(status='pending')
    return dict(validation_subjects=np.unique(g).tolist(),test_opened_by_review=False,results=results,source=suite['source'])
if __name__=='__main__':print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=1,allow_nan=False))


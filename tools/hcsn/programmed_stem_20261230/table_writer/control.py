"""Post-confirmation counterfactuals on the sole active role. No candidate selection."""
import json,sys,io,tarfile
from pathlib import Path
from roles import HERE,Reader,identity,np,need,hashlib,project
import wikisql as W
from holdout import selected


def audit(filename):
    evidence=json.loads((HERE/'HOLDOUT.json').read_bytes())['results']
    w=selected()['zero_any_loss']
    need(w[2].tolist()==[0,0,4,0,0,0] and np.count_nonzero(w)==1)
    raw=Path(filename).read_bytes()
    need(hashlib.sha256(raw).hexdigest()==W.PIN)
    parts={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:bz2') as ar:
        for p in ar:
            if p.name in ('data/train.jsonl','data/train.tables.jsonl'):
                need(p.isfile() and p.name not in parts)
                parts[p.name]=ar.extractfile(p).read()
    cols={}
    for line in parts['data/train.tables.jsonl'].splitlines():
        t=json.loads(line)
        cols[t['id']]=t['header'],t['types']
    reader=Reader()
    active=[]
    for line in parts['data/train.jsonl'].splitlines():
        rec=json.loads(line)
        q=rec['question']
        try:item=reader.code(q,*cols[rec['table_id']])
        except ValueError:continue
        if item[2]==2:active.append((item,line))
    need(len(active)==evidence['zero_any_loss']['touched'])
    rows=[]
    for (j,a,r,k),line in active:
        # Clear between records to reject a cache-only result.
        reader.base.cache.clear()
        z=project(a,r,k,w)
        m=reader.base.read
        preds=[m(a,'hia48'),m(z,'hia48'),2,m(z,'no_theta'),m(z,'static'),m(a,'static')]
        for n in (1,2,3,5,6,8,12,16):
            tmp=w.copy()
            tmp[2,2]=n
            preds.append(m(project(a,r,k,tmp),'f64'))
        rows.append([j,*preds])
    truth=[json.loads(line)['sql'] for _,line in active]
    ops=np.array([p['agg'] for p in truth])
    col=np.array([p['sel'] for p in truth])
    x=np.array(rows)
    correct=x[:,0]==col
    names=['old','edited','force_min','no_theta','static','old_static']+['boost_'+str(i) for i in (1,2,3,5,6,8,12,16)]
    output={}
    for key,y in zip(names,x[:,1:].T,strict=True):
        hit=y==ops
        loss=~hit&(x[:,1]==ops)
        gain=hit&(x[:,1]!=ops)
        output[key]=dict(op=int(hit.sum()),pair=int((hit&correct).sum()),
            op_gain=int(gain.sum()),op_loss=int(loss.sum()),pair_gain=int((gain&correct).sum()),
            pair_loss=int((loss&correct).sum()),different_from_edit=int((y!=x[:,2]).sum()))
    e=output['edited']
    for k in ('op_gain','op_loss'):need(e[k]==evidence['zero_any_loss'][k])
    for k in ('gain','loss'):need(e['pair_'+k]==evidence['zero_any_loss']['summary'][k])
    return dict(scope='official_train_active_subset_only_after_confirmation',classes=np.bincount(ops,minlength=6).tolist(),
                count=len(rows),calls=reader.base.calls,results=output,
                digest=hashlib.sha256(x.astype('<i4').tobytes()).hexdigest(),authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    print(json.dumps(audit(sys.argv[1]),indent=1,sort_keys=True))

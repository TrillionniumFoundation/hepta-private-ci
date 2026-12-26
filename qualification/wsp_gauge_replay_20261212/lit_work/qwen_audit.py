"""Audit p50c released target BF16 values and rescore held-out grouped records.
This reanalysis does not run Qwen, regenerate Astra's directions or call an API.
"""
import csv
import json
from pathlib import Path
import sys
import numpy as np
from public_inputs import verify

def sparse_update(weight,u,columns,strength=6.):
    w=np.asarray(weight)
    d=np.asarray(u)
    idx=np.asarray(columns)
    if w.ndim!=2 or d.shape!=(w.shape[0],) or not np.isclose(d@d,1.) or \
       not np.isfinite(w).all() or not np.isfinite(strength) or \
       idx.ndim!=1 or idx.dtype.kind not in 'iu' or len(np.unique(idx))!=len(idx) or \
       np.any((idx<0)|(idx>=w.shape[1])):
        raise ValueError('invalid directional edit')
    v=w.copy()
    v[:,idx]-=strength*np.outer(d,d@w[:,idx])
    return v

def patch(path):
    manifest=json.loads((path/'manifest.json').read_text())
    before=json.loads((path/'frozen_weights_manifest.json').read_text())
    info={}
    with np.load(path/'edit.npz',allow_pickle=False) as edit:
        for i,num in enumerate(('15','19')):
            item=manifest['tensors'][i]
            assert item['name']==before[num]['name']
            assert item['shape']==before[num]['shape']==[1024,3584]
            width=item['shape'][1]
            ids=edit[f't{i}_idx']
            assert ids.min()>=0 and ids.max()<1024*width
            assert np.unique(ids).size==len(ids)==item['changed_entries']
            rows=np.unique(ids//width)
            columns=np.unique(ids%width)
            assert rows.size==item['changed_rows']
            assert sorted(columns.tolist())==sorted(before[num]['selected_neurons'])
            values=edit[f't{i}_val']
            assert values.dtype==np.uint16 and values.size==ids.size
            decoded=(values.astype(np.uint32)<<16).view(np.float32)
            assert np.isfinite(decoded).all()
            nominal=before[num]['changed_values']
            info[num]={'selected_entries':nominal,'written_bf16':len(values),
                'not_changed_after_cast':nominal-len(values),'columns':len(columns),
                'rows':len(rows),'rms_written_values':float(np.sqrt((decoded**2).mean()))}
    return info

def read_scores(path,task,model):
    results={}
    for shard in range(10):
        content=json.loads((path/f'{task}_{model}_{shard}.json').read_text())
        for row in content:
            key=row['id']
            assert key not in results
            c=row['correct']
            assert set(c)<=set([0,1]) and len(c)=={'math500':4,'gsm8k':2}[task]
            results[key]=sum(c)/len(c)
    return results

def paired_stats(base,edit,rng):
    assert base.keys()==edit.keys()
    x=np.array([(base[k],edit[k]) for k in sorted(base)])
    delta=x[:,1]-x[:,0]
    d,counts=np.unique(delta,return_counts=True)
    boot=rng.multinomial(len(x),counts/len(x),size=10000)@d/len(x)
    ci=np.quantile(100*boot,[.025,.975])
    return {'questions':len(x),'original_pct':x[:,0].mean()*100,
            'edited_pct':x[:,1].mean()*100,'gain_pp':delta.mean()*100,
            'paired_question_ci95_pp':ci.tolist(),
            'improved':int(sum(delta>0)),'worsened':int(sum(delta<0))}

def analyze(path):
    rng=np.random.default_rng(20261212)
    out={'sparse_patch':patch(path)}
    for task,n in [('gsm8k',1319),('math500',500)]:
        a,b=(read_scores(path,task,m) for m in ('unedited','p50c'))
        assert len(a)==n
        out[task]=paired_stats(a,b,rng)
    with (path/'final_confirmation.csv').open() as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==len({r['id'] for r in rows})==1152
    a,b=({r['id']:int(r[m]) for r in rows} for m in ('original','edited'))
    out['practice_only']=paired_stats(a,b,rng)
    return out

if __name__=='__main__':
    root=verify(sys.argv[1])
    out=Path(sys.argv[2])
    out.mkdir(exist_ok=True,parents=True)
    stats=analyze(root/'p50c')
    body=json.dumps(stats,indent=2)+'\n'
    (out/'qwen_audit.json').write_text(body)
    print(body)

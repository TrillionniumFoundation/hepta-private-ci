"""Recompute hidden values from raw parameter bytes, apply exact edit words and score the whole grammar."""
from separate import *

def installed(teacher,parent,proof):
    models={'teacher':teacher}
    seen={}
    for name,r in proof.items():
        good=next(z for z in r['trials'] if 'patch' in z)
        patch=good['patch']
        child=replay(patch,teacher)
        assert canonical(replay(patch,child,True))==canonical(teacher)
        assert canonical(child)==patch['model']
        assert support(parent,child)==good['total_words']
        assert all(np.array_equal(child[k],teacher[k]) for k in child if k not in (HEAD,BIAS))
        models[name]=child
        seen[name]=dict(output_rows=receipt(teacher,child)['rows'],all_output_rows=receipt(parent,child)['rows'])
    return models,seen

def report(p,y,reference,split,test_id):
    valid=y!=-1
    old=split==0
    supervised=(p!=y)&valid
    old_delta=(p!=reference)&old[:,None]
    def group(idxs):
        f=supervised[idxs]
        return dict(rows=len(f),wrong=int(f.any(1).sum()),slots=int(f.sum()),correct=int((~f.any(1)).sum()))
    detail={k:group(np.flatnonzero(split==i)) for i,k in enumerate(('old','primitive','V_check','V_select','new_fixed'))}
    detail['new']=group(np.flatnonzero(~old))
    detail['whole']=group(np.arange(len(y)))
    detail['old_fixed']=group(test_id[2568:])
    detail['old_changed_supervised']=int((old_delta&valid).sum())
    detail['old_changed_all']=int(old_delta.sum())
    detail['wrong_ids']=np.flatnonzero(supervised.any(1)).tolist()
    detail['pred_sha']=canonical(dict(argmax=p))
    return detail

def confirm(a):
    p,teacher,allrows,split,idx=inputs(a.archive,a.index)
    H,d=cached(a.work)
    proof=json.loads((HERE/'separation.json').read_text())
    models,receipt_counts=installed(teacher,p,proof)
    x,y=allrows['x'],allrows['y']
    n=len(y)
    assert np.array_equal(split,d['split']) and np.array_equal(idx,d['test_idx'])
    assert np.array_equal(y[x==3].reshape(n,48),d['truth'])
    stored={k:np.empty_like(x,dtype='u1') for k in models}
    prior=np.empty_like(x,dtype='u1')
    start=time.process_time()
    for i,h in enumerate(batches(x,teacher)):
        ix=slice(i*SIZE,i*SIZE+len(h))
        assert np.array_equal(h[x[ix]==3].reshape(len(h),48,128),H[ix])
        for name,m in models.items():stored[name][ix]=logits(h,m).argmax(2)
        # Only the old rows are valid for the original input embedding.
        prior[ix]=logits(h,p).argmax(2)
        if (i+1)%256==0:print('replayed',(i+1)*SIZE,flush=True,file=sys.stderr)
    teacher_out=stored['teacher']
    assert canonical(dict(argmax=teacher_out))==json.loads((a.work/'ready.json').read_text())['reference_logits_sha']
    assert np.array_equal(teacher_out[x==3].reshape(n,48),d['teacher'])
    old=split==0
    assert np.array_equal(prior[old][x[old]==3],d['forced'][old].ravel())
    rows={}
    for name,v in stored.items():
        z=report(v,y,prior,split,idx)
        if name!='teacher':
            Y,train=labels(d,name)
            pred=v[x==3].reshape(n,48)
            assert np.array_equal(pred[train],Y[train])
            z.update(receipt_counts[name])
            z['train_rows']=len(train)
            z['exact_relative_teacher_rows']=len(z['output_rows'])==proof[name]['lower']['n']
            z['exact_relative_original_rows']=len(z['all_output_rows'])==proof[name]['original_output_lower']['n']
        rows[name]=z
    assert rows['protected']['whole']['correct']==20900 and rows['protected']['old_changed_supervised']==0
    assert rows['free']['whole']['correct']==20910
    assert rows['protected']['wrong_ids']==[i for i in rows['teacher']['wrong_ids'] if old[i]]
    return dict(rows=rows,cpu_seconds=round(time.process_time()-start,5))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    a=parser().parse_args()
    result=confirm(a)
    if a.verify:
        assert result['rows']==json.loads((HERE/'replay.json').read_text())['rows']
        print('verified fresh Transformer replay')
    else:print(json.dumps(result,sort_keys=True,indent=2))

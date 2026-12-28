"""Activation-only control readouts and a separate verification of the refined four-row solution."""
from certify import *

def audit(a):
    H,d=cached(a.work)
    p,t,*_=inputs(a.archive,a.index)
    proof=json.loads((HERE/'separation.json').read_text())
    models,_=installed(t,p,proof)
    smooth=json.loads((HERE/'refined.json').read_text())
    assert smooth['status']=='feasible' and smooth['mode']=='free'
    models['refined']=replay(smooth['patch'],t)
    q=models['refined']
    assert canonical(replay(smooth['patch'],q,True))==canonical(t)
    wide=json.loads((HERE/'wide.json').read_text())
    if wide['status']=='feasible':
        models['wide']=replay(wide['patch'],t)
        assert canonical(replay(wide['patch'],models['wide'],True))==canonical(t)
    truth=d['truth']
    for net,key in [(t,'lower'),(p,'original_output_lower')]:
        rows=receipt(net,q)['rows']
        assert len(rows)==proof['free'][key]['n']==4
        witnesses(H,truth,head(net),proof['free'][key],rows)
    summary={}
    old=d['split']==0
    for name,m in models.items():
        W=head(m)
        change=W-head(t)
        predicted=[]
        margin=1.e100
        for idx,x in blocks(H,np.arange(len(H))):
            s=score(x,W)
            pred=s.astype('f4').argmax(1)
            predicted.append(pred.reshape(-1,48).astype('u1'))
            if name in ('refined','wide'):
                true=(truth if name=='refined' else d['forced'])[idx].ravel()
                selected=s[np.arange(len(s)),true]
                s[np.arange(len(s)),true]=-np.inf
                margin=min(margin,float((selected-s.max(1)).min()))
        y=np.vstack(predicted)
        wrong=truth!=y
        mismatch=d['forced'][old]!=y[old]
        if name=='teacher':assert np.array_equal(y,d['teacher'])
        if name=='refined':assert margin>=.05-1.e-7 and not wrong.any()
        if name=='wide':assert margin>=.05-1.e-7 and np.array_equal(y,d['forced'])
        selected=np.flatnonzero((d['split']==4))
        summary[name]=dict(model=canonical(m),output_rows_vs_parent=receipt(p,m)['rows'],
                 output_rows_vs_teacher=receipt(t,m)['rows'],
                 changed_from_teacher=support(t,m),changed_from_parent=support(p,m),
                 max_abs_value=float(np.abs(W).max()),l1_change=float(np.abs(change).sum()),
                 l2_change=float(np.linalg.norm(change)),parent_output_l2=float(np.linalg.norm(head(p))),
                 all_correct=int((~wrong.any(1)).sum()),old_changed=int(mismatch.sum()),
                 old_bad=int(wrong[old].any(1).sum()),new_bad=int(wrong[~old].any(1).sum()),
                 new_test_correct=int((~wrong[selected].any(1)).sum()),
                 new_test_slots=int(wrong[selected].sum()),
                 min_target_margin=margin if name in ('refined','wide') else None,pred_sha=canonical(dict(pred=y)))
    return summary

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    a=parser().parse_args()
    report=audit(a)
    if a.verify:
        assert report==json.loads((HERE/'account.json').read_text())
        print('verified archived activation scores and four-row refined correction')
    else:print(json.dumps(report,indent=2,sort_keys=True))

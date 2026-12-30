"""Functional compression of the development-selected 209-word teacher, without new labels."""
from sparse import *

WIDTHS=(0,1,2,4,8,16,32,64)
RIDGE=1.e-4

def path(G,r):
    penalized=G.copy()
    penalized[np.arange(128),np.arange(128)]+=RIDGE
    selected=[128]
    answers={}
    for step in range(max(WIDTHS)+1):
        block=penalized[np.ix_(selected,selected)]
        coeff=np.linalg.solve(block,r[selected])
        if step in WIDTHS:
            z=np.zeros(129)
            z[selected]=coeff
            answers[step]=(z,selected[1:].copy())
        if step==max(WIDTHS):break
        cross=penalized[selected,:]
        ell=penalized.diagonal()-np.einsum('ij,ij->j',cross,np.linalg.solve(block,cross))
        residual=r-cross.T@coeff
        gain=residual**2/np.maximum(ell,RIDGE*.5)
        gain[selected]=-np.inf
        pick=int(np.argmax(gain))
        assert ell[pick]>=RIDGE-1e-9
        # Compare against the minimized penalized objectives before and after the selected step.
        old=coeff@r[selected]
        selected.append(pick)
        fit=np.linalg.solve(penalized[np.ix_(selected,selected)],r[selected])
        assert abs(fit@r[selected]-old-gain[pick])<1.e-6
    return answers

def project(p,teacher,x,y,g):
    H=hidden_states(x,teacher).reshape(-1,128)
    phi=np.column_stack([H,np.ones(len(H))])
    dense=logits(H,teacher)
    y=y[x==3]
    rival=np.delete(dense,3,axis=1).max(1).astype('f8')
    delta=H@(teacher[HEAD][3].astype('f8')-p[HEAD][3])
    gap=np.abs(dense[:,3]-rival)
    models={}
    diagnostics={}
    for style,w in [('plain',np.ones(len(delta))),('focused',1/(1+gap)**2)]:
        def stats(ids):
            u=phi[ids]
            return (u.T*w[ids])@np.column_stack([u,delta[ids]])
        local=[stats(np.repeat(g==i,48)) for i in range(-1,4)]
        S=sum(local)
        pooled=stats(np.ones(len(delta),bool))
        assert np.allclose(S,pooled,rtol=1e-9,atol=1e-8)
        direct=path(pooled[:,:129],pooled[:,129])
        for n,(beta,ids) in path(S[:,:129],S[:,129]).items():
            b0,ix=direct[n]
            assert ids==ix and np.allclose(beta,b0,atol=1.e-7)
            m=dict(teacher)
            m[HEAD]=p[HEAD].copy()
            m[HEAD][3]=(p[HEAD][3].astype('f8')+beta[:128]).astype('f4')
            v=H@m[HEAD][3].astype('f8')
            lo=(rival-v)[y==3].max()
            hi=(rival-v)[y!=3].min()
            b=teacher[BIAS][3].astype('f8')+beta[128]
            if lo<hi:b=np.clip(b,.75*lo+.25*hi,.25*lo+.75*hi)
            m[BIAS]=p[BIAS].copy()
            m[BIAS][3]=np.float32(b)
            name=f'{style}_{n}'
            models[name]=m
            pred=logits(H,m)
            err=pred[:,3].astype('f8')-dense[:,3]
            diagnostics[name]=dict(channels=ids,weight_count=support(p,m),model=canonical(m),
                    max_abs=float(np.abs(err).max()),rmse=float(np.sqrt(np.mean(err**2))),
                    margin_window=float(hi-lo),bias=float(m[BIAS][3]),
                    edited_weights=[float(m[HEAD][3,j]) for j in ids],
                    dev_wrong=int((pred.argmax(1)!=y).sum()))
    return models,diagnostics

def run(archive,index):
    p,official,e,check,select,test=load(archive,index)
    grid=json.loads((ROOT/'sparse.json').read_text())
    x,y,g,_=data(e,check,select,test)
    teacher=apply(p,grid['picks']['257'])
    start=time.process_time()
    models,info=project(p,teacher,x,y,g)
    fit_time=time.process_time()-start
    models.update(teacher=teacher,mag8=apply(p,grid['picks']['96']),mag16=apply(p,grid['picks']['128']))
    result={}
    parent_old_head=[]
    for name,d in [('fixed',test),('selection',select)]:
        target=d['y']
        preds={k:[] for k in models}
        for H in batches(d['x'],teacher):
            if name=='fixed':parent_old_head.append(logits(H,p).argmax(2))
            for k,m in models.items():preds[k].append(logits(H,m).argmax(2))
        stats={}
        for k,a in preds.items():
            pred=np.vstack(a)
            if name=='fixed':stats[k]=metrics(test,pred)
            else:stats[k]=dict(**accuracy(target,pred),sha=canonical(dict(pred=pred)))
        result[name]=stats
        if name=='fixed':
            old=np.vstack(parent_old_head)[2568:]
            assert not (d['x'][2568:]==7).any()
            valid=target!=-1
            reference=np.vstack(preds['teacher'])
            out={}
            for k,arr in preds.items():
                pred=np.vstack(arr)
                out[k]=dict(old_changed=int(((old!=pred[2568:])&valid[2568:]).sum()),
                    old_changed_all=int((old!=pred[2568:]).sum()),
                    teacher_difference_new=int(((reference[:2568]!=pred[:2568])&valid[:2568]).sum()))
            result['difference']=out
        print('projected',name,len(target),file=sys.stderr,flush=True)
    original=json.loads((ROOT/'evaluation.json').read_text())['table']
    for name,key in [('teacher','picks_257'),('mag8','picks_96'),('mag16','picks_128')]:
        assert result['fixed'][name]['sha']==original[key]['sha']
    return dict(arms=info,**result,fit_seconds=round(fit_time,6))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=options()
    result=run(args.archive,args.index)
    if args.verify:
        old=json.loads((ROOT/'projection.json').read_text())
        for obj in [result,old]:obj.pop('fit_seconds')
        assert old==result
        print('verified projected updates')
    else:print(json.dumps(result,separators=(',',':'),sort_keys=True))

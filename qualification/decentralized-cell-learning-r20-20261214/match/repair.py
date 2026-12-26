"""Post-hoc projection into the parent-argmax interval. No old truth. Re-evaluate the actual readouts."""
from online import *
from scalar import value32

def verified(args):
    t=clock()
    training=read_json('online')['results']
    low,high=training['lock']
    assert low==0 and high>0
    md=models(args)
    base=md['embed']
    W=bias_free(base)
    data=Material(args.work,GROUPS)
    stamp=clock()
    bounds=[]
    for key in GROUPS:
        if key.endswith('old'):
            signals=codes(data.data(key,'embed')[0],W)
            bounds.append(span(signals,data.arrays[key]['oldref']))
    assert guard(np.vstack(bounds)).tolist()==[low,high]
    setup=elapsed(stamp)
    start=clock()
    rows=[]
    points={high,high-1}
    for i,row in enumerate(training['rows']):
        q=int(order32(row['bias']))
        repaired=min(max(q,low),high-1)
        points.add(repaired)
        rows.append(dict(id=i,before=q,after=repaired))
    allocation=elapsed(start)
    results={}
    for word in sorted(points):
        b=float(value32(word))
        assert word==int(order32(b))
        child=W.copy()
        child[3,128]=b
        model=assign(base,child)
        digest=canonical(model)
        changes=receipt(base,model)
        assert canonical(replay(changes,replay(changes,base),True))==canonical(base)
        predictions={}
        for k in GROUPS:
            H,y=data.data(k,'embed')
            predictions[k]=assess(H,y,head(model))[1]
        prior=[key for key in GROUPS if key.endswith('old')]
        delta=int(sum(np.count_nonzero(predictions[k]!=data.arrays[k]['oldref']) for k in prior))
        assert (word<high)==(delta==0)
        hits={}
        for k in GROUPS:
            if k.endswith('new'):
                hits[k]=int((predictions[k]==data.arrays[k]['target']).all(1).sum())
        results[str(word)]=dict(model=digest,pred=canonical(predictions),bias=b,changed=delta,**hits)
    for i,row in enumerate(rows):
        before=training['rows'][i]
        after=results[str(row['after'])]
        assert after['changed']==0 and before['ok']==(row['before']==row['after'])
        if before['ok']:assert before['pred']==after['pred'] and before['model']==after['model']
        row['test_delta']=after['testnew']-before['new_test']
    return dict(rows=rows,models=results,transition=high,raw_records=len(training['rows']),
        timing=dict(rederive=setup,plan=allocation,total=elapsed(t)))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    a=CLI().parse_args()
    emit('repair',verified(a),a.verify,['timing'])

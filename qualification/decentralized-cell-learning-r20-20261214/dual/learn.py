from core import *

def trial(root,tau):
    text,y,ids,info,source=load(tau)
    split_at=info["training"]
    x=target(y[:split_at])
    all_results={}
    for arm in ('parent','candidate'):
        t=Tiny(root,arm)
        assert t.check()==41760
        g,n,truth,base=device_math(t)
        h=hidden(t,text)
        b=h[:split_at]
        random=np.linalg.qr(np.random.default_rng(431).normal(size=(32,10)))[0]
        def edit(xx):
            w=base.copy()
            w[:,:5]+=n@least(b@n,xx-b@base[:,:5])
            return w
        w=edit(x)
        z,rel,record=floor_readback(root,t,w,g,truth)
        assert record['domain_bound']<.49
        new=hidden(z,text)
        assert np.array_equal(h,new)
        record.update(legacy=old_tests(t,z),distribution=distribution(t,z))
        assert record['legacy']['changed']==0
        methods={
            'joint':new@rel[:,:5],
            'joint_ideal':h@w[:,:5],
            'device_alone':h@base[:,:5],
            'original':h@t.embedding[ALL[:5]].T,
            'joint_shuffled':h@edit(np.random.default_rng(100).permutation(x))[:,:5],
            'free10':h@n@least(b@n,x),
            'random10':h@random@least(b@random,x),
            'free32':h@least(b,x),
            'constant':np.tile(x.mean(0),(len(h),1))}
        record.update(wrong_roundoff=int(sum(msg(methods['joint_ideal'])!=msg(methods['joint']))),
            rank_tr=int(np.linalg.matrix_rank(b@n)),
            norm=float(np.linalg.norm(w)),results={})
        for name,a in methods.items():
            preds=msg(a)
            record['results'][name]=dict(train=int(sum(preds[:split_at]==y[:split_at])),**rate(preds[split_at:],y[split_at:],ids))
        all_results[arm]=record
        print(arm,[(k,v['correct'],v['original']['clean']) for k,v in record['results'].items()],flush=True,file=sys.stderr)
    return dict(rows=info,results=all_results)

if __name__=='__main__':
    print(json.dumps(trial(*sys.argv[1:]),indent=2,sort_keys=True))

from packed import *

def refine(root,tau):
    x,y,s,q,t,ids=corpus(tau)
    keep=np.arange(len(x))
    trail=[]
    old_fit=None
    while True:
        a,b=x[keep],y[keep]
        if len(a)<40:raise ArithmeticError('too few rows')
        g,c=a.T@a,a.T@b
        assert np.array_equal(sum(a[s[keep]==j].T@a[s[keep]==j] for j in range(4)),g)
        assert np.array_equal(sum(a[s[keep]==j].T@b[s[keep]==j] for j in range(4)),c)
        idx=greedy(g,c)
        ev={r.tobytes() for r in q[:,idx]}
        seen={r.tobytes() for r in a[:,idx]}
        mask=np.array([r.tobytes() not in ev for r in a[:,idx]])
        novel=np.array([r.tobytes() not in seen for r in q[:,idx]])
        models={k:fit(g,c,v) for k,v in [('selected',idx),('all',list(range(513)))]}
        decisions={k:decide((q if k=='all' else q[:,idx])@w) for k,w in models.items()}
        if old_fit is None:old_fit=novel
        info=dict(train=len(a),deleted=int(sum(~mask)),indexed=len(seen),novel=int(sum(novel)),
                  all_scores={k:rate(v,t,ids) for k,v in decisions.items()},
                  first_unseen={k:rate(v[old_fit],t[old_fit],ids[old_fit]) for k,v in decisions.items()})
        trail.append(info)
        print(len(a),len(seen),sum(mask),sum(novel),file=sys.stderr,flush=True)
        if mask.all():break
        keep=keep[mask]
    assert not seen & ev
    programs={}
    for arm in ['parent','candidate']:
        for basis in ['model','random']:
            r=install_both(root,arm,models['selected'],q[:,idx],t,ids,basis,emit=basis=='model')
            programs[arm+'_'+basis]=r
    return dict(columns=idx,trials=programs,trail=trail,controls={'selected40':trail[-1]['all_scores']['selected']})

if __name__=='__main__':
    print(json.dumps(refine(*sys.argv[1:]),sort_keys=True,indent=2))

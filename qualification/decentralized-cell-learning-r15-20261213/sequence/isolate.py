"""A transient branch keeps post-first results from changing future preconditions."""
from credit import *
def evaluate4(te,first,models,critic,arm):
    (beta,small),avg,_=critic
    for i,(j,m) in enumerate(windows(te)):
        assert j==te[i]
        calls,choice=initiate(j,m,first[i],models)
        if choice is not None:
            x,t,nxt,gap=choice
            value,cost=x@beta
            v,c=x[:6*28]@small
            go={'always':True,'never':False,'state':value>0,'margin':gap>.5,
                'tool':avg[t]>0,'fee':value>max(1,cost)/16,'small':v>0,
                'small_fee':v>max(1,c)/16,'high':value>.1,'low':value>-.1}[arm]
            if go:
                # enter() replaces each touched list and never mutates its old value.
                parent=m.st.copy()
                extend(calls,j,m,nxt,models)
                m.st=parent
        yield j,calls

def trial4():
    out=defaultdict(lambda:np.zeros((N,len(KEYS)),int))
    first_all={}
    choices={}
    for f,groups,te in w.splits(True):
        tr=np.sort(np.concatenate(groups))
        seen={seq[z] for z in tr}
        critic=calibrate(tr,isolated=True)
        first=w.scores(w.rebuild(tr),te)
        models=fit(tr)
        for arm in ['always','never','tool','margin','state','small','small_fee','fee','high','low']:
            for j,calls in evaluate4(te,first,models,critic,arm):
                assert first_all.setdefault(j,calls[:1])==calls[:1]
                if arm=='always':choices[j]=[calls]
                elif arm=='never':choices[j].append(calls)
                else:assert calls in choices[j]
                out[arm][j]=score(j,calls,seen)
        print(f,file=sys.stderr,flush=True)
    assert len(first_all)==N
    assert all((v[:,0]==1).all() and (v[:,14]==0).all() and
               np.array_equal(v[:,11:13],out['never'][:,11:13]) for v in out.values())
    result=report(out)
    old=json.loads((HERE/'guard.json').read_text())['score_sha256']
    assert result['score_sha256']['never']==old['stop_once']
    a,b=out['never'],out['always']
    for v in out.values():
        assert ((v==a).all(1)|(v==b).all(1)).all()
    delta=b[:,4]-a[:,4]
    result['exact_oracle']={'wins':int(sum(delta>0)),'losses':int(sum(delta<0)),
        'full':int(np.maximum(a[:,4],b[:,4]).sum()),
        'net16':int(np.maximum(16*a[:,4]-a[:,13],16*b[:,4]-b[:,13]).sum())}
    result['vs_stop']={}
    for name,v in out.items():
        gain=v[:,4]-a[:,4]
        result['vs_stop'][name]=dict(wins=int(sum(gain>0)),losses=int(sum(gain<0)),
                delta_net16=int(16*sum(gain)-sum(v[:,13]-a[:,13])))
    return result

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(trial4(),sort_keys=True,indent=2))

"""Compare native intervals with all original Actor calls, including pruned parent states."""
from replay import *
PINS={"action.py":"356a3af4befb903c1cfb29366f7598aa76aedc9d0c43a9424e6474aca4939427","build.py":"e1f1984d7cc5d741c670bc22049a2e035ca61f2534bbc1721fb967ea873d86b6","emit.py":"b55c198733b89c3faf3583649d39da3a34881f5abd15e7b2f5ee6b85d39addc1","hia.json":"0ec2606f287142652eb602dd22bc0ab73b0d19fefd612ec37a5bceea66c7ddb2"}
LIB='0170857dd59cc984f7d705c35899edbb9b3be59df0fbd2acf270e5964aad44a4'
DIR=Path('action_guard')
def original(w,obj):
    policy=w.Policy(obj)
    rows=[];chosen=[];masks=[]
    f=w.f
    for j,key in enumerate(f.keys):
        number,_,id=key.split(':')
        i=int(id)
        g,o,prior=w.entries[number]
        state=o['states'][i]
        mask=o['masks'][i]
        p=o['public']
        assert list(w.legal(p,state))==mask
        pred=policy.predict(p,state)
        obs=pred['q'][1:4]+[pred['logit'],pred['q'][5]]
        assert pred['q'][4]==-pred['q'][5] and pred['q'][0]==0
        rows.append(obs)
        a=w.argmax(pred,mask)
        chosen.append(a)
        masks.append(sum(2**i for i,v in enumerate(mask) if v))
        if obj is f.parent:
            assert tuple(map(F,pred['q']))==f.bank[key]['scores']
    return np.asarray(rows,float),list(map(int,chosen)),masks
def check_native(w,models):
    for n,h in PINS.items():bind(DIR/n,h)
    bind(DIR/'actions.so',LIB)
    sys.path.insert(0,str(DIR.resolve()))
    from action import Engine
    e=Engine(expected_binary=LIB)
    data={}
    f=w.f
    for name,obj in models.items():
        obs,chosen,masks=original(w,obj)
        tic=time.process_time_ns()
        W=np.array(head(obj),float)
        result,details=e.evaluate(W,f.H,masks,f.A.tolist(),observed=obs)
        elapsed=(time.process_time_ns()-tic)/1e6
        diff=np.asarray(chosen)!=f.A
        clear=[row['status']=='certified' for row in details]
        dis=[row['status']=='disproved' for row in details]
        assert all(not(c and a) and not(d and not a) for c,d,a in zip(clear,dis,diff))
        truth=e.certify(W,f.H,masks,chosen,observed=obs)
        result.pop('first_failure')
        truth.pop('first_failure')
        result.update(consistent=truth,wrong=int(sum(diff)),reachable_wrong=int(sum(diff&w.kept)),
            bound_ms=elapsed,model=sha(pack(obj)))
        data[name]=result
        print(name,result['certified'],result['wrong'],result['min_gap_units'],truth['certified'],flush=True)
    # An observed logit outside the interval must not be accepted.
    bad=obs.copy()
    bad[-1,3]+=.125
    try:e.certify(W,f.H,masks,chosen,observed=bad)
    except ValueError:pass
    else:raise AssertionError('stale observations')
    return data
def main(b,root):
    f=Frozen(b)
    w=WorldBank(f)
    combo=copy.deepcopy(f.q)
    combo['network']['w2'][3]=f.b['network']['w2'][3].copy()
    combo['network']['b2'][3]=f.b['network']['b2'][3]
    with np.load(root/'sol.npz',allow_pickle=False) as data:
        candidate=propose(f,data['w'],f.b)
    scores=check_native(w,dict(E6=f.parent,Q46=f.q,B17=f.b,sum=combo,sparse=candidate))
    assert scores['sparse']['complete']
    out=dict(arms=scores,code=sha(Path(__file__).read_bytes()),lib=LIB,bad_observation_rejected=True,active=False)
    print(dump(Path('action_probe.json'),out))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

"""Run independent native recurrences without feeding reference outputs to the HIA path."""
import numpy as np,hashlib,time,itertools,sys
from r2_assign import m,draw,families,trace,initial,need,save,sha
from r2_hia import bits,real
def verify(module,fields,compiled,root,seed=193716042):
    bank,decays=initial()
    rng=np.random.default_rng(seed)
    for x in [0.,-0.,1.,-1.,2.**-1074,-2.**-1074,8.,-8.]:
        need(module.positive(bits(x))==int(x>0),'positive')
    ties=0;steps=0;phase=[];records=[]
    for law in families:
        x,y=draw(rng,64,law)
        x=np.vstack([x,-x])
        phase.append((law.name,x))
    for j in range(1,11):
        phase.append(('exhaustive'+str(j),np.array(list(itertools.product((-1,1),repeat=j)),dtype='i1')))
    phase.append(('boundary',np.array([[s]*(96-j)+[-s]*j for s in (1,-1)for j in range(97)],dtype='i1')))
    zero=bits(.5)
    total=0
    begin=time.process_time()
    for name,x in phase:
        n,t=x.shape
        steps+=(t+1)*n
        total+=n
        b=np.full((n,2,2),.5);a=b.copy()
        archive=[]
        for j in range(t+1):
            ix=x[:,j]+1 if j<t else np.ones(n,'i1')
            q=bank[ix]
            b=q[:,:,0]*b+q[:,:,1]*a+q[:,:,2]
            a=q[:,:,3]*a+q[:,:,4]
            archive.append(np.stack((b,a),axis=-1).copy())
        ref=np.stack(archive,axis=1).view('<u8').reshape(n,t+1,8)
        states=np.empty_like(ref)
        logits=np.empty((n,len(fields)))
        raw=np.empty((n,4))
        for i,row in enumerate(x):
            lanes=[(zero,zero)]*4
            for j,symbol in enumerate((row+1).tolist()+[1]):
                nextstate=[]
                for k,(prev,ready) in enumerate(lanes):
                    key=k,symbol,prev,ready
                    bn=module.lane_b(*key);an=module.lane_a(*key)
                    nextstate.append((bn,an))
                    states[i,j,2*k]=bn;states[i,j,2*k+1]=an
                lanes=nextstate
            v=tuple(module.delta(lanes[j][s],lanes[j+1][s]) for j in (0,2)for s in (0,1))
            raw[i]=[real(u)for u in v]
            for j,k in enumerate(fields):
                z=getattr(module,k)(*v)
                logits[i,j]=real(z)
                need(module.positive(z)==int(real(z)>0),'native comparison')
        need(np.array_equal(ref,states),'state bits')
        u,_=trace(x,bank,decays)
        need(np.array_equal(u.view('<u8'),raw.view('<u8')),'readout inputs')
        a=m.features(u)
        expected=np.stack([m.score(w,a) for w in fields.values()],axis=1)
        need(np.array_equal(logits>0,expected>0),'decision')
        ties+=int(np.sum(logits==0.))
        records.append(dict(name=name,n=n,t=t,states=sha(states.tobytes()),stream=sha(x.tobytes()),
            actions=sha((logits>0).tobytes()),host=sha(expected.tobytes()),native=sha(logits.tobytes()),
            largest_error=np.abs(logits-expected).max(0).tolist(),
            differing_score_bits=(logits.view('<u8')!=expected.view('<u8')).sum(0).tolist(),
            smallest_abs=np.min(abs(logits),axis=0).tolist()))
    save(root,'native_comparison.json',dict(seed=seed,compiled=compiled,program=sha((root/'terminal24.hepta').read_bytes()),
        samples=total,lane_state_pairs=steps*4,head_calls=total*len(fields),delta_calls=total*4,ties=ties,
        positive_controls=8,heads=list(fields),stages=records,state_bit_discrepancies=0,input_bit_discrepancies=0,decision_errors=0))
    print('cpu',time.process_time()-begin)

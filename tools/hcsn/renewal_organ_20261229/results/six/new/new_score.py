"""Reveal numerical targets only after all five unchanged reads have been pinned."""
import io,json
import numpy as np
from six_blind import ARMS,read,legal,sha
from six_devscore import save
def pairs(sp,y,old,new):
    a=old[sp]==y[sp];b=new[sp]==y[sp]
    def tally(left,right):
        return dict(old=int(left.sum()),new=int(right.sum()),gain=int((right&~left).sum()),loss=int((left&~right).sum()))
    return dict(n=int(sp.sum()),six=tally(a.all(1),b.all(1)),
        four=tally(a[:,[0,1,3,4]].all(1),b[:,[0,1,3,4]].all(1)),
        slots=[tally(x,z)for x,z in zip(a.T,b.T)])
def score(jobs,pins,wave,source,d):
    src=json.loads(read(wave/'new_wave.json',source))
    y={}
    for job,pin in zip(jobs,pins,strict=True):
        seal=json.loads(read(job/'new_seal.json',pin))
        if seal['wave']!=source:raise ValueError('source')
        with np.load(io.BytesIO(read(job/'new_predictions.npz',seal['file'])),allow_pickle=False)as a:z=dict(a)
        if {k:sha(v.tobytes())for k,v in z.items()}!=seal['arrays']or set(z)&set(y):raise ValueError('duplicate')
        y.update(z)
    if set(y)!=set(ARMS)or not all(legal(a,1600)for a in y.values()):raise ValueError('arms')
    key=np.load(io.BytesIO(read(wave/'key.npy',src['key'])),allow_pickle=False)
    assert key.shape==(1600,11)and key.dtype.str=='<i4'
    assert set(map(tuple,key[:,[0,9,10]].tolist()))=={(i,e,r)for i in range(400)for e in range(2)for r in range(2)}
    ids=np.lexsort((key[:,10],key[:,9],key[:,0]))
    k=key[ids].reshape(400,4,11)
    assert (k[:,:,:9]==k[:,:1,:9]).all()
    meta=k[:,0,:];truth=meta[:,3:9]
    assert legal(truth,400)and truth.min()>=0 and len(set(map(tuple,truth.tolist())))==400
    out={};gate=[]
    for arm,output in y.items():
        scores={}
        pred=output[ids].reshape(400,4,6)
        for i,name in [(0,'natural'),(2,'equal')]:
            def group(sp):return pairs(sp,truth,pred[:,i],pred[:,i+1])
            whole=group(np.ones(400,bool))
            scores[name]=dict(all=whole,base=[group(meta[:,1]==j)for j in range(4)],
                variant=[group(meta[:,2]==j)for j in range(4)],
                per_letter=[group(truth[:,3]==j)['slots'][3]for j in range(25)])
            if arm in ('hdiff0','ediff0','duration'):
                for metric in ('six','four'):
                    a=whole[metric]
                    gate.append(a['gain']>a['loss'])
        out[arm]=scores
    assert len(gate)==12
    save(d,'new_grades.json',dict(arms=out,required=12,increased=sum(gate),transfer=all(gate)))

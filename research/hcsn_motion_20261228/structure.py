"""Post-score structural checks. No label or subject file is opened."""
import argparse
import json
from pathlib import Path
import numpy as np
if __package__:
    from . import motion as m
    from .replay import PIN,signals,tally
else:
    import motion as m
    from replay import PIN,signals,tally


def theorem():
    w,b = m.program()
    m.require(np.array_equal(b,np.array([[1,2,2]+[0]*9]*3+[[1,-2,-2]+[0]*9]*3)),
              'family clock')
    for part in [w[:3],w[3:]]:
        m.require((part[:,[2,4]]==part[:1,[2,4]]).all(),'gyro terms common to siblings')
    shared = np.array([0,5,4,1,1,0,0,0,0,0,0,0])
    rest = w-np.array([[1]]*3+[[-1]]*3)*shared
    m.require(np.max(np.abs(rest[:3]).sum(axis=1))==5 and
              np.max(np.abs(rest[3:]).sum(axis=1))==4,'class-specific residuals')
    # Even the worst value of walking's two penalties leaves -16 units of residual.
    m.require(np.array_equal(rest[0],[1,0,0,0,0,0,0,0,0,0,-1,-1]),'flat lower bound')
    c = np.arange(-48,81,2)
    v = np.arange(-256,257)
    q,t = np.meshgrid(v,c)
    a = np.stack((q,-q),axis=2).astype('<f4')/512
    u = np.repeat(t[:,:,None],2,axis=2).astype('<f4')/32
    delta = m.compute29(a,u)
    m.require(np.all(delta[:,256]==0) and np.min(np.diff(delta,axis=1))>0,'strictly ordered')
    return dict(q29_pairs=int(delta.size),minimum_increment_words=int(np.diff(delta,axis=1).min()),
                score_words=m.digest(delta))


def inspect(source,record):
    doc = json.loads(record.read_bytes())
    m.require(doc['protocol']==PIN,'binding')
    x = signals(source)
    y = {}
    groups = {}
    masks = {}
    for k in m.VARIANTS:
        v = m.codes(x,k)
        masks[k] = v
        d,t = m.ideal(v)
        y[k] = m.choose(m.score(d,t))
        m.require(m.digest(y[k].astype('u1'))==doc['predictions'][k],'frozen prediction')
        groups[k] = np.stack([m.choose(d[:,j:j+3,0]) for j in (0,3)],axis=1)
        for j in [0,3]:
            m.require(np.array_equal(m.choose(m.score(d[:,j:j+3],t[:,j:j+3])),groups[k][:,j//3]),
                      'sibling order')
    m.require(np.array_equal(groups['both'],groups['acc_only']),'gyro cannot change sibling order')
    v = masks['both']
    m.require(np.array_equal(v,masks['reverse']),'time reversal invariance')
    activity = 5*v[:,1]+4*v[:,2]
    m.require(np.all(y['both'][activity>96]<3) and np.all(y['both'][activity < -112]>=3),
              'energy guarantee')
    def route(a,b):
        family = (y[a]<3)!=(y[b]<3)
        return dict(changed_family=tally(family),changed_within_family=tally((y[a]!=y[b])&~family))
    return dict(nonlabel_proof=theorem(),protocol=PIN,reversed_codes_equal=True,
                motion_forced_by_energy=tally(activity>96),still_forced_by_energy=tally(activity < -112),
                acceleration_only=route('both','acc_only'),scrambled=route('both','scramble'),
                unique_codes=int(len(np.unique(v,axis=0))),
                unique_ideal_scores=int(len(np.unique(m.score(*m.ideal(v)),axis=0))))


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('source',type=Path,nargs='?')
    p.add_argument('--record',type=Path,default=m.HERE/'predictions.json')
    opt = p.parse_args()
    print(json.dumps(inspect(opt.source,opt.record) if opt.source else theorem(),sort_keys=True,indent=2))

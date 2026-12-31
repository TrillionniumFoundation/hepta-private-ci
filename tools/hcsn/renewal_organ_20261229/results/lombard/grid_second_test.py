"""Synthetic-only unit and property checks. No corpus paths, file loading or network."""
from pathlib import Path
from fractions import Fraction
from itertools import product
import json,hashlib,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from grid_second import evaluate,_sign

ARMS='audio vision seed edited shuffled ordinary duration'.split()
def arm(d,k):return d['names'].tolist().index(k)
def shift(d):
    i=np.flatnonzero(d['valid'][:,1]);rep=np.arange(len(d['meta']),dtype=np.int64)
    rep[i]=np.roll(i,len(i)//2);d['permutation']=rep
def make(fold,counts=(100,100,100)):
    lines=[]
    for group,n in enumerate(counts):
        # Deliberately interleaved modes. IDs are synthetic and never printed.
        for j in range(n):lines.append((5*(group+1)+fold,j%2,j%4))
    m=np.array(lines,dtype=np.int32);n=len(m)
    z=np.tile((m[:,2]+1)%4,(len(ARMS),1)).T.astype(np.int8)
    z[:,3]=z[:,5]=m[:,2]
    q=dict(meta=m,names=np.array(ARMS),pred=z,valid=np.ones((n,2),bool),
       emitted=np.repeat(np.arange(4,dtype=np.int8)[:,None],6,axis=1))
    shift(q);return q
def copies(a,b):return tuple({k:v.copy()for k,v in d.items()}for d in (a,b))
def randomized():
    rng=np.random.default_rng(37)
    tested=0
    for trial in range(60):
        pair=[]
        for h in [0,1]:
            d=make(h,rng.integers(1,13,size=int(rng.integers(1,5))))
            y=d['meta'][:,2];n=len(y)
            y[rng.random(n)<.17]=-1
            a,b=rng.random((2,n))<.83
            b&=a;d['valid']=np.stack([a,b],axis=1)
            d['pred']=rng.integers(-1,4,(n,len(ARMS)),dtype=np.int8)
            d['pred'][~a]=-1
            for k in ARMS[1:6]:d['pred'][~b,arm(d,k)]=-1
            shift(d)
            pair.append(d)
        out=evaluate(*pair)
        for key,subset in [('hold0',pair[:1]),('hold1',pair[1:]),('combined',pair)]:
            m=np.concatenate([d['meta']for d in subset]);pred=np.concatenate([d['pred']for d in subset])
            z=out[key]['all'];groups=np.unique(m[:,0])
            hit=(m[:,2,None]==pred)&(m[:,2,None]>=0)
            means=np.array([hit[m[:,0]==j].mean(0)for j in groups]).mean(0)
            assert z['n']==len(m)
            for idx,k in enumerate(ARMS):
                h=z['arms'][k]
                assert h['correct']==hit[:,idx].sum()and abs(h['speaker_accuracy']-means[idx])<1.e-14
                if k=='edited':continue
                d=hit[:,3].astype(int)-hit[:,idx].astype(int)
                gains=z['edited_vs'][k]
                assert (gains['gains'],gains['losses'])==(int((d==1).sum()),int((d==-1).sum()))
                assert gains['speaker_sign']['wins']==sum(d[m[:,0]==s].sum()>0 for s in groups)
            tested+=1
    return tested

def check():
    a,b=make(0),make(1)
    old=copies(a,b)
    z=evaluate(a,b);serialized=json.dumps(z,allow_nan=False)
    assert z['primary']['passed'] and z['primary']['pooled_speaker_sign']['p']==.03125
    assert z['combined']['all']['delivery']['strict_success']==600
    assert z['combined']['all']['edited_vs']['ordinary']['changed_prediction']==0
    assert z['hold0']['p']['n']==z['hold0']['l']['n']==150
    assert z['contract']['both_match_nominal_mode_counts']
    assert not any('ids'in k for k in z['contract'])
    for x,y in zip((a,b),old):
        assert all(np.array_equal(v,y[k])for k,v in x.items())
    labels=[]
    def refuse(key,f):
        x,y=copies(a,b)
        f(x,y)
        try:evaluate(x,y)
        except ValueError:labels.append(key)
        else:raise AssertionError(key)
    def change(name,k,r,c,v):refuse(name,lambda x,y:x[k].__setitem__((r,c),v))
    change('dev_leak','meta',0,0,7)
    change('other_hold','meta',0,0,6)
    change('mode','meta',0,1,2)
    change('truth','meta',0,2,-2)
    change('bad_prediction','pred',0,0,4)
    change('readout_outside','emitted',0,0,4)
    change('inconsistent_readers','emitted',0,0,3)
    def no_sound(x,y):
        x['valid'][0,0]=False;x['pred'][0,:]=-1
    refuse('paired_video_without_audio',no_sound)
    change('video_invalid_prediction' ,'valid',0,1,False)
    change('audio_invalid_prediction','valid',0,0,False)
    refuse('bad_meta_dtype',lambda x,y:x.update(meta=x['meta'].astype(np.int64)))
    refuse('bad_mask_dtype',lambda x,y:x.update(valid=x['valid'].astype('i1')))
    refuse('bad_prediction_shape',lambda x,y:x.update(pred=x['pred'][:-1]))
    refuse('bad_permutation_shape',lambda x,y:x.update(permutation=x['permutation'][:,None]))
    refuse('bad_emission_width',lambda x,y:x.update(emitted=x['emitted'][:,:5]))
    refuse('object_names',lambda x,y:x.update(names=x['names'].astype(object)))
    refuse('duplicate_arm',lambda x,y:x['names'].__setitem__(0,'vision'))
    refuse('missing_required',lambda x,y:x['names'].__setitem__(0,'other'))
    refuse('unshifted',lambda x,y:x.update(permutation=np.arange(len(x['meta']),dtype=np.int64)))
    refuse('duplicate_donor',lambda x,y:x['permutation'].__setitem__(0,0))
    def odd(x,y,wrong=False):
        x['valid'][1,1]=False;x['pred'][1,1:6]=-1;shift(x)
        if wrong:
            ii=np.flatnonzero(x['valid'][:,1]);x['permutation'][ii]=np.roll(ii,-(len(ii)//2))
    refuse('odd_inverse',lambda x,y:odd(x,y,True))
    def misplaced(x,y):odd(x,y);x['permutation'][1]=0
    refuse('invalid_donor_moved',misplaced)
    refuse('empty',lambda x,y:x.update(meta=x['meta'][:0]))
    refuse('missing_array',lambda x,y:x.pop('emitted'))
    x,y=copies(a,b);odd(x,y)
    x['valid'][0]=False;x['pred'][0]=-1;x['meta'][0,2]=-1;shift(x)
    x['meta'][2,2]=-1
    # -1 vs -1 is not a success. A valid positive guess with unknown truth also fails.
    q=evaluate(x,y)['hold0']['all']
    assert q['n']==300 and q['arms']['edited']['correct']==297
    assert q['arms']['edited']['refused']==2 and q['arms']['edited']['answered_wrong']==1
    assert q['delivery']['strict_success']==297
    # Duration and audio can remain available when video is unavailable.
    x,y=copies(a,b);odd(x,y)
    assert evaluate(x,y)['contract']['hold0']['shift']==149
    for d in (x,y):
        d['names']=np.array(ARMS+['plain_audio'])
        d['pred']=np.column_stack([d['pred'],d['pred'][:,0]])
    assert evaluate(x,y)['combined']['all']['replay']['audio_vs_plain_audio']['all_predictions_equal']
    x['pred'][1,-1]=-1
    assert evaluate(x,y)['combined']['all']['replay']['audio_vs_plain_audio']['only_one_refused']==1
    x,y=make(0,(1,)),make(1,(2,))
    x['valid'][:]=False;x['pred'][:]=-1;shift(x)
    y['valid'][0,1]=False;y['pred'][0,1:6]=-1;shift(y)
    z=evaluate(x,y)
    assert z['contract']['hold0']['moved']==z['contract']['hold1']['moved']==0
    assert z['hold0']['l']['defined']==False and z['hold0']['all']['n']==1
    x,y=copies(a,b)
    ys=y['meta'][:,0]
    mask=ys==ys.max();y['pred'][mask,0]=y['pred'][mask,3]
    q=evaluate(x,y)['primary']
    assert not q['passed']and q['pooled_speaker_sign']['p']==.0625 and q['pooled_speaker_sign']['ties']==1
    x,y=copies(a,b)
    x['pred'][:,0]=x['pred'][:,3];y['pred'][:,0]=y['pred'][:,3]
    q=evaluate(x,y)['primary']['pooled_speaker_sign']
    assert (q['ties'],q['p'])==(6,1.)
    x=make(0,(10,1,1));y=make(1,(10,10,10))
    x['pred'][10:,[0,3]]=x['pred'][10:,[3,0]]
    f=evaluate(x,y)
    q=f['hold0']['all']['edited_vs']['audio']
    assert q['strict_row_gain'] and not q['strict_speaker_gain'] and not f['primary']['passed']
    # A mismatch in just one independent acoustic reader blocks the all-reader endpoint.
    x,y=copies(a,b)
    for d in (x,y):d['emitted'][0,5]=1
    h=evaluate(x,y)
    q=h['combined']['all']['delivery']
    assert q['strict_speaker_accuracy']==.75 and q['speaker_accuracy_per_audio_reader']==[1.,1.,.75]
    assert q['strict_success']==450 and q['strict_per_audio_reader']==[600,600,450]
    assert h['primary']['passed'] and not h['contract']['emitted_identity']
    for d in (x,y):d['emitted'][:]=0
    q=evaluate(x,y)['combined']['all']['delivery']
    assert q['strict_success']==150 and q['unanimous_but_not_full_success']==450
    # Name lookup, not fixed columns. Same schema in another order must score identically.
    x,y=copies(a,b)
    y['names']=y['names'][::-1];y['pred']=y['pred'][:,::-1]
    assert evaluate(x,y)==evaluate(a,b)
    signs=0
    for n in range(11):
        values=[sum(bits)for bits in product((-1,1),repeat=n)]
        for pos in range(n+1):
            v=_sign(pos,n-pos,4)
            brute=Fraction(sum(abs(t)>=abs(2*pos-n)for t in values),2**n)
            assert v['p']==float(brute) and v['below_005']==(brute<Fraction(1,20))
            signs+=1
    return dict(all_synthetic=True,script=hashlib.sha256((Path(__file__).with_name('grid_second.py')).read_bytes()).hexdigest(),
        malformed_refused=labels,exact_tail_cases=signs,randomized_aggregates=randomized(),
        full_synthetic_six_wins_p=.03125,five_wins_one_tie_p=.0625,
        full_but_conflicting_physical_reader_counts=[600,600,450],unanimously_wrong_when_constant=450,
        full_denominator_minus_unknowns_and_failures=[300,297],all_passed=True)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(json.dumps(check(),sort_keys=True,indent=1))

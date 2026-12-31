"""Array-only aggregation. Optional labels can be supplied by a separately authorized scorer."""
import numpy as np
if __name__=='__main__':
    from pathlib import Path
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parent))
import six_front as g


def count(frames,offset,primary,second,truth=None):
    """Use flat [sum T,31] i16 and N+1 offsets. Outputs are aggregate counts only."""
    f,o,a,b=map(np.asarray,(frames,offset,primary,second))
    if f.ndim!=2 or f.shape[1]!=31 or f.dtype!=np.dtype('<i2'):raise ValueError('feature matrix')
    if o.ndim!=1 or o.dtype.kind not in 'iu' or not len(o) or o[0]!=0 or o[-1]!=len(f) or np.any(o[1:]<o[:-1]):
        raise ValueError('offset')
    n=len(o)-1
    def validity(x):
        if x.shape!=(n,6) or x.dtype.kind not in 'iu':raise ValueError('shape')
        legal=((x>=0)&(x<g.SIZES)).all(1)
        if not np.all(legal|(x==-1).all(1)):raise ValueError('invalid six')
        return legal
    ca,cb=map(validity,(a,b))
    q=np.array([g.accept_frames(f[s:t])for s,t in zip(o,o[1:])],dtype=bool)
    d4=ca&cb&(a[:,g.ACTION]==b[:,g.ACTION]).all(1)
    d6=ca&cb&(a==b).all(1)
    policies=dict(primary=ca,signal=ca&q,agree4=d4,agree6=d6,signal4=q&d4,signal6=q&d6)
    info=dict(n=n,signal=int(q.sum()),second=int(cb.sum()))
    if truth is not None:
        y=np.asarray(truth)
        known=validity(y)
        hit4=known&ca&(a[:,g.ACTION]==y[:,g.ACTION]).all(1)
        hit6=known&ca&(a==y).all(1)
        info['known']=int(known.sum())
    for name,passed in policies.items():
        row=dict(sent=int(passed.sum()),blank=int((~passed).sum()))
        if truth is not None:
            row['unknown_sent']=int((~known&passed).sum())
            for size,hit in (('action',hit4),('sentence',hit6)):
                row[size]=dict(correct=int((passed&hit).sum()),incorrect_known=int((passed&known&~hit).sum()),
                        lost_correct=int((~passed&hit).sum()),blocked_known_errors=int((~passed&known&ca&~hit).sum()))
        info['policy_'+name]=row
    return info


if __name__=='__main__':
    a=np.zeros((4,6),dtype='i4')
    b=a.copy();b[0,-1]=1;b[1]=-1
    a[2]=-1
    y=a.copy();y[2]=0;y[3]=-1
    f=np.zeros((800,31),dtype='<i2')
    o=np.array([0,200,400,600,800])
    q=count(f,o,a,b,y)
    if q['policy_agree4']['sent']!=2 or q['policy_agree6']['sent']!=1 or q['policy_signal4']['sent']!=0:
        raise ValueError('agreement')
    if q['policy_agree4']['unknown_sent']!=1 or q['policy_signal6']['sentence']['lost_correct']!=2:
        raise ValueError('truth')
    if 'known'in count(f,o,a,b):raise ValueError('blind')
    print('aggregate toy comparison OK')

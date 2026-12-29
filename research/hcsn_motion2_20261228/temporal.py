"""Label-free causal and reversal checks. These never define new predictions."""
import argparse
import json
from pathlib import Path
import numpy as np
if __package__:
    from . import motion2 as m
    from .witness import check as witness
    from .replay2 import PIN,signals,digest,feature_matrix,require,tally
else:
    import motion2 as m
    from witness import check as witness
    from replay2 import PIN,signals,digest,feature_matrix,require,tally


def structural():
    w,b = m.program()
    base = np.arange(-384,385,dtype=np.int32)
    minimum = 1<<29
    # Include ticks not reachable under the linear constraints for a stronger finite check.
    for first in range(0,257,32):
        clock = np.arange(first,min(first+32,257),dtype=np.int32)
        q,c = np.meshgrid(base,clock)
        d = np.stack((q,-q),axis=2).astype('<f4')/1024
        t = np.repeat(c[:,:,None],2,axis=2).astype('<f4')/128
        integer = m.compute29(d,t)
        require((integer[:,384]==0).all(),'zero origin')
        minimum = min(minimum,int(np.diff(integer,axis=1).min()))
    require(minimum>0,'within-clock order')
    # The 12:16 angular patterns and phase weights are genuinely class-specific.
    for table in [w,b]:
        for group in [table[:3],table[3:]]:
            require(len(np.unique(group[:,12:17],axis=0))==3,'class degeneracy')
    synthetic = witness()
    require(synthetic['phase_pairs_changed'] and synthetic['phase_settings_with_axis_effect']
            and synthetic['reversals_changed'] and synthetic['minimum_margin']>1.e-4,'witness')
    return dict(synthetic=synthetic,checked_scores=769*257,least_order_step=minimum)


def check_split(x,frozen):
    v = feature_matrix(m,x,'both')
    reverse = feature_matrix(m,x,'reverse')
    controlled = feature_matrix(m,x,'no_direction')
    odd = [11,15,16]
    assumed = v.copy()
    assumed[:,odd] *= -1
    n = len(x)
    require(m.digest(v)==frozen['field']['both']['codes'],'original code')
    require(m.digest(reverse)==frozen['field']['reverse']['codes'],'reverse code')
    require(m.digest(controlled)==frozen['field']['no_direction']['codes'],'ablated code')
    require(np.array_equal(v[:,odd],-reverse[:,odd]),'directional parity')
    stable = np.all(reverse==assumed,axis=1)
    # Nonzero differences in nominally even features can only come from finite arithmetic.
    none = ~np.any(v[:,odd],axis=1)
    score = m.score(*m.ideal(v))
    y = m.choose(score)
    z = m.choose(m.score(*m.ideal(reverse)))
    blank = m.choose(m.score(*m.ideal(controlled)))
    require(np.all(blank[none]==y[none]),'non-directional subset')
    touched = (y!=z)
    family = ((y<3)==(z<3))
    order = np.sort(score,axis=1)
    gap = order[:,-1]-order[:,-2]
    prior = np.sort(m.score(*m.ideal(reverse)),axis=1)
    far = (gap>1.e-4)&((prior[:,-1]-prior[:,-2])>1.e-4)
    return dict(n=n,odd_parity_rows=n,all_even_equal=tally(stable),direction_absent=tally(none),
                changed=tally(touched),changed_same_family=tally(touched&family),
                changed_both_moving=tally(touched&family&(y<3)),
                changed_same_family_strict=tally(touched&family&far&stable),
                changed_without_odd=tally(touched&none),unique_codes=len(np.unique(v,axis=0)),
                unique_scores=len(np.unique(score,axis=0)))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--new',type=Path)
    p.add_argument('--old',type=Path)
    p.add_argument('--record',type=Path,default=m.HERE/'predictions.json')
    args = p.parse_args()
    output = dict(protocol=PIN,theorem=structural())
    if args.new or args.old:
        require(args.new and args.old,'both cohorts')
        record = args.record.read_bytes()
        output['predictions'] = digest(record)
        output['cohorts'] = {}
        for split,folder in [('train',args.new),('test',args.old)]:
            block = json.loads(record)['cohorts'][split]
            output['cohorts'][split] = check_split(signals(folder,split),block)
    print(json.dumps(output,sort_keys=True,indent=2))

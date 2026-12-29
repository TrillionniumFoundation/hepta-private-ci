"""Check interval accounting on specified synthetic counts, separate from the access protocol."""
from pressure import GROUPS,one,bench,split
from audit import DETAIL,TARGET
from collections import Counter
import json
def synthetic(slot):
    scale=10_000_000+slot*100_000
    splitpos=DETAIL.index('B')+1
    pieces=[Counter(DETAIL[:splitpos]),Counter(DETAIL[splitpos:])]
    for c in pieces:
        for k in c:c[k]*=scale
    total=sum(pieces,Counter())
    actor=sum(total.values())+1_000_000
    return dict(slot=slot,arm='T',before_B_ns=pieces[0],after_B_ns=pieces[1],intervals_ns=total,
                charge=dict(parent_ns=sum(total.values()),actor_ns=actor,before_B_group_ns=sum(pieces[0].values())+500_000,
                            after_B_group_ns=sum(pieces[1].values())+500_000))
def main():
    rows=[synthetic(k) for k in range(4)]
    result=bench(rows)
    assert len(result['counterfactual'])==8
    expected_counts=[0]*8
    groups=list(GROUPS)
    for mask in range(1,1<<8):
        keep=[g for i,g in enumerate(groups) if (1<<i)&mask==0]
        if all(sum(r['full'][g] for g in keep)+r['outside_ns']<=TARGET for r in result['trials']):
            expected_counts[mask.bit_count()-1]+=1
    assert expected_counts==[v['fits_if_zeroed'] for v in result['counterfactual']]
    for i,trial in enumerate(result['trials']):
        assert trial['after_B']['store_open']==(10_000_000+i*100_000)*4
        assert trial['before_B_outside_ns']==trial['after_B_outside_ns']==500_000
    return dict(synthetic=True,qualification=False,checked_subsets=255,by_size=expected_counts)
if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    print(json.dumps(main(),sort_keys=True,indent=2))

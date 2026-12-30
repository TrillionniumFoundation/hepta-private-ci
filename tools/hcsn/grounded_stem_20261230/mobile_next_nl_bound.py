"""Finite robustness of already decoded integer semantic scores, not of language or parameters."""
from itertools import product
import json
from mobile_next_nl_field import W,MINIMUM,MARGIN
from mobile_next_runtime import check


def winner(scores):
    z=sorted(scores,reverse=True)
    return scores.index(z[0]) if z[0]>=MINIMUM and z[0]-z[1]>=MARGIN else -1


def evaluate():
    allowed={}
    veto=0
    low=0
    high=0
    veto_high=-12289
    worst=4096
    for f in product((0,1),repeat=12):
        values=[sum(a*b for a,b in zip(f,w,strict=True)) for w in W]
        low=min(low,min(values))
        high=max(high,max(values))
        if any(f[5:]):
            check(winner(values)==-1,'unguarded signature')
            veto+=1
            veto_high=max(veto_high,max(values))
            continue
        setting,up,down,total,endpoint=f[:5]
        conflict=up and down or (up or down) and (setting or total)
        impossible=endpoint and not (up or down)
        action=setting or up or down or total
        if conflict or impossible or not action:
            continue
        expected=3 if total else 0 if setting or endpoint else 1 if up else 2
        check(winner(values)==expected,'bad intent')
        first,second=sorted(values,reverse=True)[:2]
        allowed[''.join(map(str,f[:5]))]=dict(scores=values,index=expected,gap=first-second)
        # A drop of the leader and an increase of its closest rival can coincide.
        worst=min(worst,first-MINIMUM,(first-second-MARGIN)//2)
    radius=min(worst,MINIMUM-1-veto_high)
    check(radius==170 and len(allowed)==7 and veto==4064 and low>=-12288 and high<=4096,'finite envelope')
    witness=allowed['01001']['scores'].copy()
    witness[0]-=radius+1
    witness[1]+=radius+1
    check(winner(witness)==-1,'non-sharp radius')
    return dict(limits=[low,high],veto_count=veto,veto_max=veto_high,nonveto=allowed,
                score_radius=radius,beyond=witness)


if __name__=='__main__':
    print(json.dumps(evaluate(),sort_keys=True))

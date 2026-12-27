"""Alias-safe action intersections and affine proposal constraints.

Actual baseline score words are affine offsets. The proposal is NOT an
identity for a rounded Actor. Serialize, rerun the original Actor, certify.
"""
from fractions import Fraction as F
import struct
import numpy as np


def words(values):
    return struct.pack('<'+'d'*len(values), *map(float,values))


def classes(worlds, baselines):
    assert len(worlds)==len(baselines)
    groups={}
    for wi,(world,baseline) in enumerate(zip(worlds,baselines)):
        assert len(world['hidden']) == len(world['scores']) == len(world['masks'])
        for n,(i,_) in enumerate(world['keys']):
            feature=world['hidden'][i]
            assert len(feature)==49 and float(feature[-1])==1.0
            scores=world['scores'][i]
            mask=world['masks'][i]
            terminal=min((a for a in (0,4,5) if mask[a]),key=lambda a:(-scores[a],a))
            effective={terminal}|{a for a in (1,2,3) if mask[a]}
            action=world['baseline'][n]
            assert action in effective
            assert action==min(effective,key=lambda a:(-scores[a],a))
            safe={a for a in effective if baseline['advantage'][n][a]>=0}
            assert action in safe
            key=(words(feature),bytes(mask),words([scores[a] for a in (0,4,5)]))
            if key not in groups:
                groups[key]={'nodes':[],'feature':np.asarray(feature,dtype=np.float64),
                    'scores':list(map(float,scores)),'mask':list(mask),'terminal':terminal,
                    'effective':effective,'safe':set(safe),'baseline':action,
                    'first':(wi,n),'score_words':words(scores)}
            group=groups[key]
            assert words(scores)==group['score_words'], 'same representation must have same baseline score words'
            assert group['baseline']==action and group['terminal']==terminal
            assert group['effective']==effective
            group['safe'].intersection_update(safe)
            group['nodes'].append((wi,n))
    answer=list(groups.values())
    for group in answer:
        assert group['baseline'] in group['safe']
        group['unsafe']=group['effective']-group['safe']
    return answer


def coefficient(feature,winner,loser):
    assert winner!=loser
    row=np.zeros((3,49),dtype=np.float64)
    if winner in (1,2,3):
        row[winner-1]+=feature
    if loser in (1,2,3):
        row[loser-1]-=feature
    return row.ravel()


def safety_rows(groups):
    """Half each actual baseline positive margin; zero remains feasible."""
    rows=[]
    for gi,group in enumerate(groups):
        a0=group['baseline']
        for unsafe in sorted(group['unsafe']):
            gap=F(group['scores'][a0])-F(group['scores'][unsafe])
            assert gap>=0
            assert gap>0 or a0<unsafe, 'first-argmax baseline identity violated'
            margin=gap/2
            rhs=margin-gap
            assert rhs<=0
            rows.append({'group':gi,'winner':a0,'loser':unsafe,
                'a':coefficient(group['feature'],a0,unsafe),'b':rhs,
                'required_margin':margin,'baseline_gap':gap,'anchor':False})
    return rows


def anchor_rows(groups,index,action,margin):
    assert isinstance(margin,F) and margin>0
    group=groups[index]
    assert action in group['safe'] and action!=group['baseline']
    answer=[]
    for other in sorted(group['effective']-{action}):
        gap=F(group['scores'][action])-F(group['scores'][other])
        answer.append({'group':index,'winner':action,'loser':other,
            'a':coefficient(group['feature'],action,other),'b':margin-gap,
            'required_margin':margin,'baseline_gap':gap,'anchor':True})
    return answer


def occupancy_safety_rows(groups,baselines,occupancies):
    """Predeclared ablation: recompute intersections using only old occupancy.

    An unvisited alias member must not silently contribute a safety row to
    this ablation. The full-program safety check remains independent.
    """
    reduced=[]
    for group in groups:
        seen=[(wi,n) for wi,n in group['nodes'] if occupancies[wi][n]>0]
        safe=set(group['effective'])
        for wi,n in seen:
            safe.intersection_update(a for a in group['effective'] if baselines[wi]['advantage'][n][a]>=0)
        copy=dict(group);copy['safe']=safe;copy['unsafe']=group['effective']-safe
        assert group['baseline'] in safe
        reduced.append(copy)
    return safety_rows(reduced)


def action_opportunities(groups,baselines,occupancies,weights):
    """Ranking data, not a selected anchor, parameter fit or new policy gain."""
    answer=[]
    for gi,group in enumerate(groups):
        for action in sorted(group['safe']-{group['baseline']}):
            gain=sum((weights[wi]*occupancies[wi][n]*baselines[wi]['advantage'][n][action]
                for wi,n in group['nodes']),F(0))
            assert gain>=0
            answer.append({'group':gi,'action':action,'baseline':group['baseline'],
                'baseline_occupancy_gain':gain,
                'minimum_advantage':min(baselines[wi]['advantage'][n][action] for wi,n in group['nodes']),
                'first':group['first'],'terminal':action in (0,4,5)})
    return answer


def matrix(rows):
    if not rows:
        return np.empty((0,147)),np.empty(0)
    return np.stack([r['a'] for r in rows]),np.asarray([float(r['b']) for r in rows])

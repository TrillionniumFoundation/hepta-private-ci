"""Recompute developer controls under pinned, public TRAIN only."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from world_sanity import originals
from world_recompute import *
def control(name,board,act,side):
    n=len(board);o=act['slot'];target=act['destination'][o]
    if name=='gold_main':return [o,*target]
    if name=='slot_only':return [o,*board[o]]
    if name=='point_only':return [(o+1)%n,*target]
    if name=='empty':return [0,*board[0]]
    if name=='other_existing':
        a=max(range(n),key=lambda i:sum(delta(board[i],b)for b in board))
        j=min((i for i in range(n)if i!=a),key=lambda i:sum(delta(board[i],b)for b in board))
        return [a,*board[j]]
    if name=='outlier_center':
        center=[sum(q[k]for q in board)/n for k in range(3)]
        u=max(range(n),key=lambda i:delta(board[i],center))
        return [u,*center]
    raise LookupError
def controls(worlds):
    out={}
    for k in ['gold_main','slot_only','point_only','empty','other_existing','outlier_center']:
        group=[]
        for w in worlds:
            b=w['initial'].copy();roll=[];ind=[]
            for a in w['actions']:
                x=control(k,a['previous'],a,w['side'])
                ind.extend([x]*a['repetitions'])
                if w['complete']:
                    y=control(k,b,a,w['side'])
                    roll.append(y);b[y[0]]=tuple(y[1:])
            group.append(dict(independent=ind,chain=roll))
        out[k]=group
    return out
def diagnostic_roll(worlds):
    c=Counter()
    for w in worlds:
        b=w['initial'];s=w['side'];z=w['terminal']
        start=Counter()
        for a in w['actions']:
            t=a['slot'];p=a['destination'][t]
            start['y_within']+=abs(p[1]-a['previous'][t][1])<=s
            start['secondary']+=a['secondary']
            start['valid']+=a['valid']
            start['collocated_target']+=any(k!=t and delta(q,p)<=s for k,q in enumerate(a['previous']))
        c.update(start)
        c['final_no_changes']+=all(delta(x,y)<=s for x,y in zip(b,z))
        c['final_in_allowance_without_action']+=sum(delta(x,y)<=s for x,y in zip(b,z))
        c['objects']+=len(z)
    return c
def test_synthetic(score,visit,rollout):
    # Massive uncommanded change in a second slot, coincident source & target, and tolerance.
    row={'board':[[0,0,0],[4,0,0]],'side':1,'text':'','decoration':'blank'}
    a={'valid':True,'slot':0,'point':[5,0,0],'secondary':True}
    case={'complete':True,'initial':row['board'],'steps':[{'rows':[row],'after':[[5,0,0],[6,0,0]],'gold':a}]}
    v=rollout(case,[[0,5,0,0]]);assert v['all_steps']==1 and v['final_all']==0
    u=visit(row,{**a,'point':[4,0,0]},[1,4,0,0])
    assert u['target']==1 and u['source']==0 and u['joint']==0
    c=visit(row,{**a,'point':[4,0,0]},[0,4,0,0]);assert c['collision']==1 and c['joint']==1 and c['clear']==0
    r=visit(row,{**a,'point':[1,0,0]},[0,0,0,0]);assert r['joint']==1 and r['clear']==1
    h=visit(row,{**a,'point':[0,0,0]},[0,0,-1,0]);assert h['clear']==1
    return dict(all_steps_but_secondary_terminal_miss=True,wrong_slot_correct_target=True,overlap_can_hit_joint=True,
       stationary_correct_within_tolerance=True,no_ground_plane_check=True)
def run(train,repo):
    sys.path.insert(0,str(repo.resolve()))
    import world_metric as m
    worlds=[world(g,o)for g,o in originals(train)]
    old=[e for g in m.TYPES for e in m.group_rows(train,g,'train')]
    assert len(old)==len(worlds)==168
    for a,b in zip(worlds,old):
        assert (a['group'],a['style'],a['complete'])==(b['group'],b['style'],b['complete'])
        for x,y in zip(a['actions'],b['steps'],strict=True):
            assert x['slot']==y['gold']['slot']and x['valid']==y['gold']['valid']and x['secondary']==y['gold']['secondary']
            assert x['destination'][x['slot']]==tuple(y['gold']['point'])
    p=controls(worlds);pairs=['gold_main/slot_only','slot_only/empty','outlier_center/other_existing']
    report,extra=scoring(worlds,p,pairs)
    parent=m.score(old,p,pairs)
    cnt=compare(report,parent)
    sub={}
    for group in m.TYPES:
        cut=[i for i,q in enumerate(worlds)if q['group']==group]
        rows=[worlds[i]for i in cut];pred={k:[v[i]for i in cut]for k,v in p.items()}
        ss,j=scoring(rows,pred,[])
        sub[group]=dict(secondary=diagnostic_roll(rows),gold_chain=ss['results']['gold_main']['replay'],
                gold_details=j['gold_main'],base_chain=ss['results']['empty']['replay'])
    return dict(training_only=True,matched=cnt,synthetic=test_synthetic(m.score,m.visit,m.rollout),groups=sub,
       totals={k:dict(independent=v['independent']['all'],chain=v['replay'],details=extra[k])for k,v in report['results'].items()},
       pairs=report['comparisons'])
if __name__=='__main__':print(json.dumps(run(*(Path(x)for x in sys.argv[1:])),sort_keys=True,indent=1))

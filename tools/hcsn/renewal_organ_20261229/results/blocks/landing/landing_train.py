"""TRAIN-only retrospective diagnostic. Scores never enter project()."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import sys,json,math,os
HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME))
import landing as L
def references(where):
    global wm,wp
    src=Path(where).resolve()
    sys.path.insert(0,str(src))
    import world_metric as wm,world_parser as wp
    names=('world_train.py','world_metric.py','world_data.py','world_coords.py',
        'world_roles.py','world_parser.py','role_direct.json')
    pins={s:sha256((src/s).read_bytes()).hexdigest()for s in names}
    assert Path(wm.__file__).resolve()==src/'world_metric.py'
    assert Path(wp.__file__).resolve()==src/'world_parser.py'
    return wp.read(src/'role_direct.json'),pins
def draft(seq,g,mode,reference=None,oldmaps=None,engine=None):
    runs=[];stats=Counter();eq=0;digest=sha256()
    for k,s in enumerate(seq):
        rows=[];chain=[];board=s['initial']
        for t in s['steps']:
            for v in t['rows']:
                if not mode:cmd=wp.predict(v,g,'field')
                else:
                    old=reference[k]['independent'][len(rows)]
                    repair=L.project(v['board'],v['side'],old,mode,engine)
                    status=repair['status'];cmd=repair['cmd']
                    stats[status]+=1
                    if status=='fixed':
                        dy=abs(cmd[2]-old[2])
                        stats['vertical_changes']+=dy!=0
                        stats['below_by_more_than_tick']+=cmd[2]+1/256<min(b[1]for b in v['board'])
                        stats['delta_over_half']+=math.dist(cmd[1:],old[1:])>v['side']/2
                        if engine is not None:
                            assert repair==L.project(v['board'],v['side'],old,mode)
                            eq+=1
                rows.append(cmd)
            if s['complete']:
                q=dict(t['rows'][0],board=board)
                a=wp.predict(q,g,'field')
                if mode:a=L.repair(board,q['side'],a,mode,engine)
                board=wm.nextboard(board,a);chain.append(a)
        runs.append(dict(independent=rows,chain=chain))
        digest.update(json.dumps([rows,chain],separators=(',',':')).encode())
    return runs,dict(status=stats,checked=eq,commands=digest.hexdigest())
def audit(seq,base,alt):
    out=Counter()
    for s,left,right in zip(seq,base,alt):
        k=0
        for t in s['steps']:
            for v in t['rows']:
                a,b=left['independent'][k],right['independent'][k];k+=1
                u=wm.visit(v,t['gold'],a);r=wm.visit(v,t['gold'],b)
                assert u['source']==r['source']
                if not u['collision']:assert a==b
                if u['clear']:assert r['clear']
                if a!=b:
                    assert u['collision']and not r['collision']
                    if u['joint']:
                        out['old_joint_changed']+=1
                        out['old_joint_lost']+=not r['joint']
                        if u['target_l2']<=.875:out['within_7_8_lost']+=not r['joint']
                    delta=math.dist(a[1:],b[1:])/v['side']
                    if u['joint'] and u['target_l2']+delta<1-1e-12:assert r['joint']
        if s['complete']:
            a=wm.rollout(s,left['chain']);b=wm.rollout(s,right['chain'])
            for metric in ('all_steps','final_all','source_target','object_hits'):
                out['chain_'+metric+'_won']+=max(0,b[metric]-a[metric])
                out['chain_'+metric+'_lost']+=max(0,a[metric]-b[metric])
    return out
def train(source,training,engine=None):
    g,pins=references(source)
    # Pass a literal split. Do not inspect any held-out file.
    seq=[r for kind in wm.TYPES for r in wm.group_rows(Path(training),kind,'train')]
    base,first=draft(seq,g,None)
    preds={'field':base};info={'field':first}
    for mode in L.MODES:
        alt,stats=draft(seq,g,mode,base,engine=engine)
        info[mode]=stats;preds[mode]=alt
    for mode in L.MODES:
        info[mode]['audit']=audit(seq,base,preds[mode])
    report=wm.score(seq,preds,[mode+'/field'for mode in L.MODES])
    summary={}
    for m,b in report['results'].items():
        panels=b['independent']
        summary[m]=dict(rows=panels['all'],chain=b['replay'],subgroups={
            k:{name:panels[k][name]for name in ['n','joint','collision','clear','half']}
            for k in wm.TYPES})
        if m!='field':
            summary[m]['pairs']=report['comparisons'][m+'/field']
    return dict(split='train',sources=pins,info=info,summary=summary)
if __name__=='__main__':
    print(json.dumps(train(*sys.argv[1:]),indent=1,sort_keys=True))


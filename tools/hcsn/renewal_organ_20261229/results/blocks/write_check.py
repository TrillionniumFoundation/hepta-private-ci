"""Replay the direct edit, undo, squared-distance guards and world feedback with no labels in inference."""
import json,sys,math,struct
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from world_metric import TYPES,group_rows,visit,check,score,nextboard
from world_write import candidate,form,arithmetic,apply
from world_dominance import guarded,dominates,possible
from world_bind import infer,direct,read
from world_refine import propose
from collections import Counter
def verify():
    data=json.loads((HERE/'world_write.json').read_bytes())
    versions=data['runs'][0]['versions']
    check(len(versions)==2,'recorded versions')
    for w,h in zip(versions,data['banks'],strict=True):
        rebuilt=form(w)
        check(rebuilt==h,'recompiled')
    state=list(versions[0]);delta=data['runs'][0]['steps'][0]['delta']
    for j,z in enumerate(delta):state[j]+=z
    check(state==versions[-1],'update')
    for j,z in enumerate(delta):state[j]-=z
    check(state==versions[0],'reversal')
    return {name:arithmetic(w)for name,w in zip(['initial','edited'],versions,strict=True)}
def action(row,cmd,group,weights):
    if group in ('box','board','retained'):return guarded(row,cmd,group)
    old=direct(cmd)
    nxt,m=propose(row,cmd,'safe')
    if group=='safe':return nxt
    return nxt if weights[group][m]>0 else old
def replay(seq,g,weights):
    arms=['initial','edited','safe','box','board','retained']
    output={n:[]for n in arms};cases={n:Counter()for n in arms}
    for s in seq:
        val={k:dict(independent=[],chain=[])for k in arms}
        boards={k:s['initial']for k in arms}
        for step in s['steps']:
            goal=step['gold']
            for row in step['rows']:
                cmd=infer(row,g);old=direct(cmd)
                val['initial']['independent'].append(old)
                if possible(row):
                    u,v,w=goal['point']
                    check(max(abs(u),abs(w))<=1.000001 and abs(v-.1)<=.000001,'box domain')
                before=visit(row,goal,old)
                for k in arms[1:]:
                    a=action(row,cmd,k,weights)
                    val[k]['independent'].append(a)
                    if old==a:continue
                    after=visit(row,goal,a)
                    d=before['target_l2']-after['target_l2']
                    check(after['joint']>=before['joint']and after['half']>=before['half']and after['clear']>=before['clear'],'loss')
                    if k in ('board','box'):check(d>=0,'board dominance')
                    if k=='retained'and before['target']:check(d>=0,'in-ball dominance')
                    cases[k].update(changed=1,closer=int(d>0),further=int(d<0),
                         former_near_further=int(before['target']and d<0),
                         former_joint_further=int(before['joint']and d<0),distance_gain_q=round(d*65536))
            for k in arms:
                v=dict(step['rows'][0],board=boards[k])
                pick=action(v,infer(v,g),k,weights)
                boards[k]=nextboard(boards[k],pick)
                val[k]['chain'].append(pick)
        for k in arms:output[k].append(val[k])
    return output,cases
def test(root):
    weights=verify()
    g=read(HERE/'role_direct.json')
    seq=[s for k in TYPES for s in group_rows(root,k,'train')]
    pred,info=replay(seq,g,weights)
    rep=score(seq,pred,[k+'/initial'for k in pred if k!='initial']+['edited/safe'])
    return dict(diagnostic=info,scores=rep)
if __name__=='__main__':print(json.dumps(test(Path(sys.argv[1])),sort_keys=True,indent=1))

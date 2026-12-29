"""Reconcile HIA artifacts in protocol order and retain every Q24 input and output."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from decision import score, certify, fixed, square
from stage import read, digest, inputs, lane0, require, quant, Q, F, L, D, B, PARENT, HEADS, ORIGINALS, PROTOCOL

METHODS = ('admit','never','always','constant','laplace','readonly','last')
ENDS = (4,8,12,16)
RADIUS = (Q+9999)//10000


def gate_words(a,b,y):
    s = [[square(q,t) for q,t in zip(row,y)] for row in (a,b)]
    sums = list(map(sum,s))
    bounds = [[sum(q[i] for q in map(fixed,row)) for i in range(2)] for row in s]
    code = (0 if sums[1]>=sums[0] or bounds[1][0]>=bounds[0][1]
            else 1 if bounds[1][1]<bounds[0][0] else 2)
    return [code,*sums,*bounds[0],*bounds[1]]


def interval(a,b,y):
    """All individual logits may vary independently by RADIUS ticks."""
    def shift(s,direction):
        return [q+(2*v-1)*direction*RADIUS for q,v in zip(s,y)]
    def decision(sign):
        old,new = shift(a,sign),shift(b,-sign)
        return certify(old,new,y,gate_words(old,new,y))['decision']
    hardest,easiest = decision(1),decision(-1)
    require(not hardest or easiest,'monotonicity')
    return dict(radius_q24=RADIUS, all_accept=hardest,all_reject=not easiest)


def report(task,rows,stored):
    y = task['y']
    require(len(rows)==16 and all(r['repo']==task['repo'] for r in rows),'stream')
    q,h = [np.array([r[k] for r in rows],dtype='<i8') for k in ('q','h')]
    a,b,past,obs = [np.array([r[k] for r in rows],dtype='<i8')
                    for k in ('parent','candidate_q24','previous','logits')]
    x = a[3:7,8].tolist()
    child = b[3:7].tolist()
    actual = y[4:8]
    checked = certify(x,child,actual,stored['words'])
    require(checked==stored,'qualification')
    sensitivity = interval(x,child,actual)
    take = checked['decision']
    chosen = a.copy()
    if take:
        chosen[8:,8] = b[8:]
    require(np.array_equal(chosen,obs) and not past[0].any()
            and np.array_equal(past[1:,:4],2*obs[:-1,8:12]-Q)
            and np.array_equal(past[1:,4:],obs[:-1,4:8]),'active or delayed')
    prior=(1+sum(y[:4]))/6
    est=dict(admit=(obs[8:15,8]/Q).tolist(), never=(a[8:15,8]/Q).tolist(),
             always=(b[8:15]/Q).tolist(),constant=[prior]*7,
             laplace=[(1+sum(y[:i]))/(2+i) for i in range(9,16)],
             readonly=((a[8:15,8]/Q+prior)/2).tolist(),last=y[8:15])
    test={name:score(val,y[9:16]) for name,val in est.items()}
    first_impact = np.flatnonzero(obs[:,8]!=a[:,8])
    return dict(repo=task['repo'],inputs=digest(q),hidden=digest(h),logits=digest(obs),
                take=take,prior=prior,qualify=checked['qualify'],gate=checked,stability=sensitivity,
                active=rows[8]['active'],candidate=rows[3]['proposed'],patch=rows[3]['patch'],
                first_prediction_q24=int(past[8,0]),last_parent_q24=int(obs[7,8]),
                first_active_q24=int(obs[8,8]),first_parent_q24=int(a[8,8]),
                first_disagreement_at_input=None if not len(first_impact) else 1+int(first_impact[0]),
                estimates=est,test=test)


def collect(args):
    repo,folder,dst=args.repo,args.work,args.results
    panel,target=inputs(repo)
    traces=[[] for _ in panel]
    stages=[]
    rolling=[bytes(32)]*B
    last_commit=None
    for end in ENDS:
        p=folder/f'commit{end}.json'
        commit=read(p)
        mp=folder/f'meta{end}.json'
        meta=read(mp)
        require(meta['initial_commit']==last_commit and commit['meta']==digest(mp),'commit order')
        last_commit=digest(p)
        with np.load(folder/f'body{end}.npz',allow_pickle=False) as data:
            h,q=data['h'],data['q']
            require(digest(h)==meta['hidden'] and digest(q)==meta['inputs'],'numeric frame')
        carry=np.load(folder/f'state{end}.npy',allow_pickle=False)
        require(commit['state_sha256']==[digest(x) for x in carry],'state carry')
        for i,(row,task) in enumerate(zip(commit['rows'],panel,strict=True)):
            require(row['repo']==task['repo'] and np.array_equal(q[i],lane0(task,end)),'lane')
            require(row['successes']==sum(task['y'][:4]),'edit chronology')
            for j in range(4):
                num=end-3+j
                rolling[i]=sha256(rolling[i]+q[i,j].tobytes()).digest()
                traces[i].append(dict(repo=task['repo'],input_number=num,
                    q=q[i,j].tolist(),h=h[i,j].tolist(),parent=row['parent'][j],
                    logits=row['scores'][j],candidate_q24=row['candidate'][j] if num>=4 else None,
                    previous=row['previous'][j],active=row['active'],generation=meta['generation'],
                    patch=row['patch'] if num>=4 else None,proposed=row['proposed'] if num>=4 else None,
                    prefix_sha256=rolling[i].hex(),state_q29_sha256=meta['frame_hashes'][i][j]))
        stages.append(dict(**meta,commit=last_commit,head_builds=commit['builds'],
                           heads_script=commit['script'],gate_script=commit['gate']))
    reports=[]
    for task,rows,r in zip(panel,traces,commit['rows'],strict=True):
        # A candidate only exists from input 4. Fill the unused earlier three
        # slots with the parent solely for array arithmetic before slicing.
        values=[dict(x,candidate_q24=x['parent'][8] if x['candidate_q24'] is None
                     else x['candidate_q24']) for x in rows]
        reports.append(report(task,values,r['qualify']))
    with (dst/'TRAJECTORY.jsonl').open('x') as f:
        for stream in traces:
            for row in stream:
                print(json.dumps(row,separators=(',',':'),allow_nan=False),file=f)
    with (dst/'SCORES.jsonl').open('x') as f:
        for row in reports:
            print(json.dumps(row,separators=(',',':'),allow_nan=False),file=f)
    with (dst/'STAGES.json').open('x') as f:
        json.dump(dict(stages=stages,protocol=PROTOCOL,originals=ORIGINALS,
                       script=digest(Path(__file__)),source_model=PARENT,head_order=HEADS),
                  f,indent=2,allow_nan=False,sort_keys=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('repo','work','results'):
        p.add_argument(k,type=Path)
    collect(p.parse_args())

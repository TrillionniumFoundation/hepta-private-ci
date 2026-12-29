"""Rehearse view-only, counterfactual, suffix replay and invalid mixed states."""
import copy
from dataclasses import replace
from pathlib import Path
import argparse
import json
import os
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import numpy as np
from inputs import HERE,canonical,sha,check,digest,sources,Q,identity
from replay import Replay,PAIR,FROZEN,accept_patch


def diff(left,right):
    delta=abs(left.astype(float)-right.astype(float))
    return dict(changed=int(np.count_nonzero(delta)),total=int(delta.size),max_abs=float(delta.max()))


def summary(snapshot):
    desc=snapshot.summary()
    return dict(digest=identity(desc),cursor=desc['cursor'],state=desc['state'],head=desc['head'],
                version=desc['version'],edits=desc['edits'],slots=desc['slots'],
                history_hash=identity(desc['history']),history_rows=len(desc['history']),
                retained_event_order=[r['seq'] for r in desc['history']])


def test_rejections(api,events,checkpoints,full,clean,other):
    raw,pin=checkpoints[4]
    tainted,otherpin=checkpoints[8]
    results={}
    def deny(name,fn):
        try:
            fn()
        except ValueError as e:
            results[name]=str(e)
        else:
            raise AssertionError(name+' accepted')
    deny('dirty',lambda:api.restore(tainted,otherpin,events,{'R'}))
    deny('damaged',lambda:api.restore(raw[:-1],pin,events,{'R'}))
    deny('cross_stream',lambda:api.restore(raw,pin,other,{'R'}))
    altered=copy.deepcopy(events)
    altered[1]['x'][0]*=-1.
    deny('changed_prefix',lambda:api.restore(raw,pin,altered,{'R'}))
    deny('out_of_order',lambda:api.restore(raw,pin,events[::-1],{'R'}))
    deny('unknown',lambda:api.restore(raw,pin,events,{'other'}))
    mismatch=copy.copy(api)
    mismatch.profile='alternate numeric profile'
    deny('cross_profile',lambda:mismatch.restore(raw,pin,events,{'R'}))
    mismatch=copy.copy(api)
    mismatch.ci=api.initial
    deny('wrong_weight',lambda:mismatch.restore(raw,pin,events,{'R'}))
    stale=full.edits[-1]
    proper=clean.edits[-1]
    # The retained ninth record has the same external ID and different
    # causal ancestry. Check ancestry and version independently.
    deny('old_parent',lambda:accept_patch(stale,api.initial,api.profile,
         events[8],proper['dependency'],np.zeros(1)))
    deny('absent_recipe',lambda:accept_patch(stale,api.initial,api.profile,
         events[8],proper['dependency'],np.zeros(1),available=False))
    wrong=dict(stale,parent=digest(api.initial))
    deny('wrong_dependency',lambda:accept_patch(wrong,api.initial,api.profile,
         events[8],proper['dependency'],np.zeros(1)))
    return results


def scenario(api,name,folder):
    events,probe=sources(name)
    other=sources('public' if name=='synthetic' else 'synthetic')[0]
    checkpoints={}
    costs={}
    full,costs['original_and_snapshots']=api.timed(
        lambda:api.reconstruct(events,set(),capture=checkpoints))
    view,costs['view_only']=api.timed(lambda:full.view_filter({'R'},api.slot))
    direct,costs['fresh']=api.timed(lambda:api.reconstruct(events,{'R'}))
    # Persist, reopen bytes and load a new numeric object with no reused recurrent state.
    path=folder/(name+'.npz')
    path.write_bytes(checkpoints[4][0])
    prefix=(path.read_bytes(),checkpoints[4][1])
    suffix,costs['suffix_with_decode']=api.timed(
        lambda:api.reconstruct(events,{'R'},checkpoint=prefix))
    check(canonical(suffix.summary())==canonical(direct.summary()),'reconstruction mismatch')
    check(suffix.head.tobytes()==direct.head.tobytes() and
          suffix.state.tobytes()==direct.state.tobytes(),'state bytes')
    check([p['seq'] for p in full.edits]==[4,5,9] and [p['seq'] for p in direct.edits]==[4,9]
          and direct.edits[0]==full.edits[0] and full.edits[-1]['child']!=direct.edits[-1]['child'],
          'recipe dependency')
    changed=copy.deepcopy(events)
    for e in changed:
        if e['source']=='R':
            e['x'][0]=-e['x'][0]
    changed_only,costs['changed_deleted_inputs']=api.timed(
        lambda:api.reconstruct(changed,{'R'},checkpoint=prefix))
    check(canonical(changed_only.summary())==canonical(direct.summary()),'deleted payload influence')
    before=api.meters()
    rejections=test_rejections(api,events,checkpoints,full,direct,other)
    check(before==api.meters(),'rejection consumed model')
    # Counterexamples only. No mixed state can enter the verified restore path.
    controls={'fresh':direct,'suffix':suffix,'view_only':view,
              'stale_head':replace(direct,head=full.head),
              'stale_state':replace(direct,state=full.state)}
    shots={}
    for kind,s in controls.items():
        (_,state,y),costs['probe_'+kind]=api.timed(lambda:api.consume(s,probe))
        shots[kind]=dict(scores=y.tolist(),next_state=digest(state))
    goal=np.asarray(shots['fresh']['scores'])
    for info in shots.values():
        info['diff_vs_fresh']=diff(np.asarray(info['scores']),goal)
    check(shots['fresh']==shots['suffix'],'probe mismatch')
    check(shots['view_only']['diff_vs_fresh']['changed']>0,'undemonstrated leakage')
    check(shots['stale_head']['next_state']==shots['fresh']['next_state'],'head feedback')
    check(digest(api.m.head)==digest(api.initial),'mutated original')
    return dict(stream=events[0]['stream'],source_ids=[e['record'] for e in events],
        probe_id=probe['record'],costs=costs,checkpoints={str(i):dict(bytes=len(p),sha256=h)
            for i,(p,h) in checkpoints.items()},
        states={key:summary(s) for key,s in [('original',full),('view_only',view),('fresh',direct),
            ('suffix',suffix),('changed_deleted_inputs',changed_only)]},
        view_vs_fresh=dict(recurrent_q24=diff(view.state,direct.state),
            head_f32=diff(view.head,direct.head),slot_latest_q24={k:diff(
             np.array(view.slots[k]['last']),np.array(direct.slots[k]['last'])) for k in PAIR},
            kept_rows_with_changed_output=[a['seq'] for a,b in zip(view.history,direct.history,strict=True)
                if a['all_scores']!=b['all_scores']]), probes=shots,rejections=rejections)


def collision():
    from stem import law,word,step
    q=tuple(word(np.array([v])) for v in law(np.float64(0),np.float64(0)))
    visited={}
    for i in range(32):
        state=(np.array([i],dtype=np.int64),np.array([Q//2],dtype=np.int64))
        mapped=tuple(int(v[0]) for v in step(q,*state))
        if mapped in visited:
            return dict(first=[visited[mapped],Q//2],second=[i,Q//2],same_next=mapped,
                        coefficients=[int(v[0]) for v in q])
        visited[mapped]=i
    raise AssertionError('no collision')


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    with TemporaryDirectory() as d:
        start=perf_counter_ns()
        api=Replay(d)
        info=dict(build_and_load_ns=perf_counter_ns()-start,numpy=np.__version__,
                  threads=os.environ.get('OPENBLAS_NUM_THREADS'),profile=api.profile,
                  inputs=FROZEN,source_sha256={x:sha((HERE/x).read_bytes()) for x in
                             ('run.py','replay.py')},authority='DENY_ALL',actions=0)
        results={}
        for name in ('synthetic','public'):
            results[name]=scenario(api,name,Path(d))
            (out/(name+'.json')).write_text(json.dumps(results[name],indent=2,allow_nan=False)+'\n')
            print(name,results[name]['view_vs_fresh'],flush=True)
        info.update(collision=collision(),total=api.meters(),body=api.core.report,
                    head=api.read.report,slot=api.slot.info)
        (out/'run.json').write_text(json.dumps(info,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('out',type=Path)
    run(ap.parse_args().out)

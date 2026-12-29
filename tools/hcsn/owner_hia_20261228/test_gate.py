"""Boundary probes and negative tests, separate from the eleven held-out streams."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from heads import Owner
from stage import require,Q,digest
from verify import verify,head_arrays,check_stream,check_stages,check_commits
from pack import unpack
from compare import mirror_check


def rejects(fn):
    try:
        fn()
    except ValueError as err:
        return str(err)
    raise AssertionError('invalid example was accepted')


def exercise(args):
    labels=[0]*4
    tests=[
        ('both_improve',[Q]*4,[Q//2]*4,labels,1,True),
        ('equal',[Q//3]*4,[Q//3]*4,labels,0,False),
        ('equal_brier',[Q//2]*4,[Q,0,0,0],labels,0,False),
        ('risk_reversal',[11*Q//20]*4,[Q,0,0,0],labels,0,False),
        ('clipped',[-Q,2*Q]*2,[-Q,2*Q]*2,[0,1]*2,0,False),
        ('extreme',[2*Q,-Q]*2,[-Q,2*Q]*2,[0,1]*2,1,True),
        ('one_tick',[1]*4,[0]*4,labels,2,True),
    ]
    results={}
    with TemporaryDirectory() as tmp:
        owner=Owner(tmp,args.runtime)
        for key,a,b,y,code,decision in tests:
            outcome=owner.gate(a,b,y)
            require(outcome['words'][0]==code and outcome['decision']==decision,key)
            results[key]=dict(code=code,certified=decision)
        refused={'short':rejects(lambda:owner.gate([1]*3,[1]*4,labels)),
                 'label':rejects(lambda:owner.gate([0]*4,[1]*4,[2]*4))}
        scores=np.arange(4*28,dtype='<i8').reshape(4,28)-40
        initial=list(range(-4,4))
        past,now=owner.previous(scores,initial)
        require(past[0].tolist()==initial and now[:4]==(2*scores[-1,8:12]-Q).tolist(),'previous')
    panel,target,streams,checks,meta=verify(args.repo,args.directory)
    refs=unpack(args.directory,streams,checks)
    base,children=head_arrays(target)
    i=next(j for j,row in enumerate(checks) if row['take'])
    task=panel[i]
    item=checks[i]
    for key,t,field,index in [('wrong_lane',2,'q',1),('altered_hidden',6,'h',0),
                              ('handoff',8,'previous',0),('restart',12,'previous',4),
                              ('other_head',9,'logits',16),('candidate',4,'candidate_q24',None),
                              ('model',12,'active',None)]:
        seq=deepcopy(streams[i])
        if index is None:
            seq[t][field]=0
        else:
            seq[t][field][index]+=(-Q if field=='q' else Q)
        refused[key]=rejects(lambda:check_stream(task,seq,item,target,base,children))
    for key in ('previous_state_sha256','frame_hashes'):
        meta2=deepcopy(meta)
        meta2['stages'][2][key][i]='0'*64
        refused[key]=rejects(lambda:check_stages(args.repo,meta2,panel,streams))
    meta2=deepcopy(meta)
    meta2['stages'][-1]['commit']='0'*64
    refused['last_commit']=rejects(lambda:check_commits(meta2,panel,streams,checks,children))
    h=refs['reduced'][i]
    child=children[sum(task['y'][:4])]
    source=deepcopy(item)
    source['hidden']=digest(h)
    source['logits']='0'*64
    facts,used=mirror_check(task,source,streams[i],base,child,h)
    require(used is None and facts['hidden_match'] and not facts['logits_match'],'hash fallback')
    return dict(native=results,negative=refused,unmatched_excluded=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('repo','directory','runtime'):
        p.add_argument(key,type=Path)
    print(json.dumps(exercise(p.parse_args()),indent=2,allow_nan=False))

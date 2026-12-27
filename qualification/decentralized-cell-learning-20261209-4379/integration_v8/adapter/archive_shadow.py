"""Withdraw every retained training proposal from an exact, class-only shadow cell."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256,sha1
from math import lcm
from pathlib import Path
import argparse
import json
from tau_pairs import project, git, COMMIT, PINS
from local_owner import digest, need, Q
from native_replay import module, read
from ridge import nearest_even, forward


def load(repo,domain,groups):
    static=git(repo,'ls-tree','--name-only',COMMIT+':tau_bench/envs/'+domain+'/tools').decode()
    roster=sorted(Path(x).stem for x in static.splitlines() if x.endswith('.py') and
                  not x.startswith('_') and x!='think.py')
    table={}
    for teacher,oid in sorted(PINS.items()):
        if not teacher.endswith('-'+domain):continue
        body=git(repo,'show',COMMIT+':historical_trajectories/'+teacher+'.json')
        need(sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()==oid,'git pin')
        for t in json.loads(body):
            if not 0<=t['trial']<4:continue
            p=sha256(('hepta4379tauV1|'+domain+'|'+t['info']['task']['user_id']).encode()).hexdigest()
            if p not in groups:continue
            source=(oid,t['trial'],t['task_id'])
            pairs,counts,*_=project(t['traj'],source,roster)
            need(source not in table and len(pairs)==counts['nonthink'],'archive gap')
            table[source]=tuple(pairs)
    return roster,table


def transitions(roster,pairs):
    prev=len(roster)
    out=[]
    for p in pairs:
        target=roster.index(p.name)
        out.append((prev,target))
        prev=target
    return out


def solve(counts,m,verify=False):
    """Exact ridge with unpenalized bias and one-hot preceding tool, START last."""
    mat=[[counts[j,a] for a in range(m)] for j in range(m+1)]
    n=list(map(sum,mat))
    need(sum(n)>0 and min(min(row) for row in mat)>=0,'invalid counts')
    L=lcm(*(t+2 for t in n))
    scale=[L//(t+2) for t in n]
    den=sum(t*s for t,s in zip(n,scale))
    weights=[]
    bias=[]
    for col in zip(*mat):
        num=sum(c*s for c,s in zip(col,scale))
        bias.append(nearest_even(Q*num,den))
        residual=0
        for c,t,s in zip(col,n,scale):
            diff=c*den-t*num
            # W=(C-n*b)/(n+2), bias normal equation equivalent to sum_j W[j,a]=0.
            residual+=diff*s
            weights.append(nearest_even(Q*diff,den*(t+2)))
        need(residual==0,'bias normal equation')
    if verify:
        # Alternate block elimination using Fraction, with no LCM or custom rounding.
        d=Fraction(sum(n))-sum(Fraction(t*t,t+2) for t in n)
        for a,col in enumerate(zip(*mat)):
            b=(sum(col)-sum(Fraction(t*c,t+2) for t,c in zip(n,col)))/d
            need(round(Q*b)==bias[a],'fresh intercept')
            for j,(t,c) in enumerate(zip(n,col)):
                need(round(Q*(c-t*b)/(t+2))==weights[a*(m+1)+j],'fresh coefficient')
    return dict(cell_id='cell:tau-observed-class-shadow',input_width=m+1,action_width=m,
                weights_q24=weights+[0]*(2*(m+1)),bias_q24=bias+[0,0],abstain_threshold_q24=0)


def qualify(domain,roster,records,identity):
    enc=digest(['tau:prev-nonthink-tool-or-start:v1',domain,roster])
    token=lambda h:identity.canonical_cell_head_digest_v1(h,enc,1)
    m=len(roster)
    def classify(head,prev):
        logits,abstain=forward(head,[Q*int(prev==j) for j in range(m+1)])
        if abstain or logits.count(max(logits))!=1:return -1
        return logits.index(max(logits))
    def decisions(head):
        return tuple(classify(head,j) for j in range(m+1))
    # Deterministic file-name then archive-row order; no claim of causal arrival times.
    counts=Counter()
    online=Counter()
    stream=sha256()
    manifest=[]
    for source,pairs in records.items():
        prev=m
        manifest.append(digest([source,[(p.position,p.name,p.prior,p.response_ordinal) for p in pairs]]))
        for p in pairs:
            if counts:
                parent=solve(counts,m)
                proposed=classify(parent,prev)
                online['abstain']+=int(proposed<0)
                online['predicted']+=int(proposed>=0)
                stream.update(bytes.fromhex(token(parent)))
            else:
                online['empty']+=1
            target=roster.index(p.name)
            counts[prev,target]+=1
            prev=target
            online['training_updates']+=1
    full=solve(counts,m,True)
    full_tag=token(full)
    baseline=decisions(full)
    order=list(records.items())
    left=[Counter()]
    right=[Counter()]
    for (_,p),(_,q) in zip(order,reversed(order)):
        left.append(left[-1]+Counter(transitions(roster,p)))
        right.append(right[-1]+Counter(transitions(roster,q)))
    need(left[-1]==right[-1]==counts,'initial aggregates')
    evidence=sha256()
    stats=Counter()
    for index,(source,pairs) in enumerate(order):
        coords=transitions(roster,pairs)
        outside=left[index]+right[len(order)-index-1]
        # Exercise both source-wide erasure (including empty transcripts) and
        # every distinct single-position erasure, each starting at the same root.
        for k in [-1,*range(len(pairs))]:
            first=max(0,k)
            live=counts.copy()
            live.subtract(coords[first:])
            fresh=outside.copy()
            fresh.update(transitions(roster,pairs[:first]))
            need(live==fresh,'aggregate disagreement')
            after=solve(live,m)
            cold=solve(fresh,m,True)
            tag=token(after)
            need(after==cold and token(cold)==tag,'Q24 head disagreement')
            result=decisions(after)
            if k<0:
                stats['whole_source_withdrawals']+=1
                marker=-1
            else:
                marker=pairs[k].position
                stats['position_withdrawals']+=1
                stats['affected_later_pairs']+=len(pairs)-1-k
                stats['position_head_changed']+=int(tag!=full_tag)
                stats['position_decision_vector_changed']+=int(result!=baseline)
            stats['exact_refits']+=1
            evidence.update(bytes.fromhex(digest([source,marker,tag,result])))
    return dict(stats=dict(stats),sources=len(records),classes=m,initial_head=full_tag,encoder=enc,
                training_replay=dict(online),prequential_heads_sha256=stream.hexdigest(),
                train_projections_sha256=digest(sorted(manifest)),withdrawals_sha256=evidence.hexdigest())


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('qualification',type=Path)
    parser.add_argument('tau_repo',type=Path)
    parser.add_argument('manifest',type=Path)
    args=parser.parse_args()
    read(args.qualification,'action_edit/cell_head_identity.py')
    identity=module('identity',args.qualification/'action_edit/cell_head_identity.py')
    body=args.manifest.read_bytes()
    pin=sha256(body).hexdigest()
    need(pin=='1630572806c6fb82a803bd24c4a7dad9f830e046aae11e196e8f843133ed7489','split')
    domains={dm:qualify(dm,*load(args.tau_repo,dm,set(v['train'])),identity)
             for dm,v in json.loads(body)['ids'].items()}
    print(json.dumps(dict(domains=domains,manifest_sha256=pin,commit=COMMIT,
                          source='simulated archive, roles and prior tool names only',
                          profile='train, trials 0..3, no replies, no think, no reward',
                          scope='local Python shadow, no dispatch or physical-attempt witness'),
                     sort_keys=True,indent=2))

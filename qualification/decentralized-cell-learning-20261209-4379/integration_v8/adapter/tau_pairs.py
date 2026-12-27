"""Position-sensitive public benchmark archive reader. No user-content export."""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import argparse
import json
import subprocess
from local_owner import need, digest

ROOT=Path(__file__).resolve().parent
COMMIT="59a200c6d575d595120f1cb70fea53cef0632f6b"
PINS={
    'gpt-4o-airline':'a5f0d91569e740b949b37a181993b3f1822a86f4',
    'gpt-4o-retail':'27f588d9157513c3ad11de3db9e824021152d580',
    'sonnet-35-new-airline':'303ee85957d7c49d73a438179f35f062e51a1491',
    'sonnet-35-new-retail':'f2296500688950bac6c54578752ef134961aee06',
}


def git(repo,*args):
    return subprocess.check_output(['git','-C',str(repo),*args])


@dataclass(frozen=True)
class Pair:
    source: tuple
    position: int
    name: str
    prior: str
    response_ordinal: int

    def key(self):
        return (*self.source, self.position, 0)


def project(traj, source, roster):
    """Retain class and coarse pre-state, never any arguments or content.

    The hash of prior emitted classes is an audit link. No reward use.
    No physical attempt identifier is synthesized.
    """
    stats=Counter()
    proposals,outputs=Counter(),Counter()
    names,observed=Counter(),Counter()
    pairs=[]
    state=digest(["tau-class-prefix-1"])
    activity=[]
    for j,m in enumerate(traj):
        role=m.get('role')
        if role=='tool':
            stats['tool_returns']+=1
            if m.get('name')!='think':
                outputs[m.get('tool_call_id')]+=1
                observed[(m.get('tool_call_id'),m.get('name'))]+=1
            continue
        if role!='assistant':
            continue
        calls=m.get('tool_calls') or []
        if not calls:
            stats['assistant_no_tool']+=1
            state=digest([state,"assistant_no_tool"])
            continue
        stats['all_retained_calls']+=len(calls)
        if len(calls)!=1:
            stats['multiple_in_row']+=len(calls)
            continue
        name=calls[0].get('function',{}).get('name')
        if name=='think':
            stats['excluded_think']+=1
            continue
        token=calls[0].get('id')
        stats['nonthink']+=1
        proposals[token]+=1
        names[token,name]+=1
        activity.append((token,name))
        if not isinstance(token,str) or not token.strip():
            stats['missing_id']+=1
            continue
        if name not in roster:
            stats['unknown_static_tool']+=1
            continue
        if j+1>=len(traj) or traj[j+1].get('role')!='tool':
            stats['no_adjacent_return']+=1
            continue
        response=traj[j+1]
        if response.get('tool_call_id')!=token or response.get('name')!=name:
            stats['wrong_link']+=1
            continue
        if 'content' not in response or response['content'] is None:
            stats['missing_result']+=1
            continue
        stats['position_matched']+=1
        pairs.append(Pair(source,j,name,state,j+1))
        state=digest([state,name,'return_recorded'])
    stats['local_id_unique']+=sum(proposals[i]==1 and outputs[i]==1 for i,n in activity)
    stats['local_id_name_unique']+=sum(names[i,n]==1 and observed[i,n]==1 for i,n in activity)
    stats['local_id_possible_pairs']+=sum(n*outputs[i] for i,n in proposals.items())
    stats['local_id_name_possible_pairs']+=sum(n*observed[i] for i,n in names.items())
    stats['sum_trajectory_distinct_eligible_ids']=len(proposals)
    return pairs,stats,proposals,outputs


class Index:
    """A fixed set of stored transcripts. Retractions affect only projected evidence."""
    def __init__(self):
        self.mapping={}
        self.bound={}
        self.counts=Counter()

    def ingest(self,source,pairs):
        if source in self.mapping:
            need(self.mapping[source]==pairs, 'source changed')
            return
        need(all(x.source==source for x in pairs),'foreign pair')
        order=[p.position for p in pairs]
        need(order==sorted(set(order)), 'pair order')
        self.mapping[source]=tuple(pairs)
        self.bound[source]=1<<32
        self.counts.update(x.name for x in pairs)

    def withdraw(self,source,position):
        old=self.bound[source]
        if old<=position:return 0
        removed=[p for p in self.mapping[source] if position<=p.position<old]
        self.bound[source]=position
        self.counts.subtract(p.name for p in removed)
        return len(removed)


def controls(traj,key,roster):
    pairs,*_=project(traj,key,roster)
    need(len(pairs)>1, 'pilot pairs')
    ix=pairs[0].position
    def try_change(inp):
        new,stats,*_=project(inp,key,roster)
        need(pairs[0].key() not in {p.key() for p in new}, 'bad association')
        return len(new)
    deleted=try_change(traj[:ix+1]+traj[ix+2:])
    wrong_name=try_change(traj[:ix+1]+[dict(traj[ix+1],name='unknown_fixture')]+traj[ix+2:])
    wrong_id=try_change(traj[:ix+1]+[dict(traj[ix+1],tool_call_id='mismatch_fixture')]+traj[ix+2:])
    altered=dict(traj[ix]['tool_calls'][0],id=None)
    missing=try_change(traj[:ix]+[dict(traj[ix],tool_calls=[altered])]+traj[ix+1:])
    # Duplicated local IDs and names are not sufficient for uniquely identifying a pair.
    sample=[traj[ix],traj[ix+1]]*2
    double,counts,*_=project(sample,key,roster)
    need(len(double)==2 and len({p.key() for p in double})==2 and
         counts['local_id_name_unique']==0, 'duplicate probe')
    return dict(actual_pairs=len(pairs),deleted_result=deleted,wrong_name=wrong_name,
                mismatched_id=wrong_id,missing_id=missing,duplicate_pair_count=len(double))


def analyze(repo,name,pilot):
    domain=name.split('-')[-1]
    root=COMMIT+':historical_trajectories/'+name+'.json'
    oid=git(repo,'rev-parse',root).decode().strip()
    need(oid==PINS[name],'file pin')
    static=git(repo,'ls-tree','--name-only',COMMIT+':tau_bench/envs/'+domain+'/tools').decode()
    roster=sorted(Path(x).stem for x in static.splitlines() if x.endswith('.py') and
                  not x.startswith('_') and x!='think.py')
    records=json.loads(git(repo,'show',root))
    if pilot:
        records=[r for r in records if r['trial']==0 and r['task_id']==0]
        need(len(records)==1,'pilot')
    aggregate=Counter()
    proposals,returns=Counter(),Counter()
    idx=Index()
    classes=[]
    allraw=Counter()
    flags={}
    for r in records:
        key=(oid,r['trial'],r['task_id'])
        need(key not in idx.mapping,'duplicate task and trial')
        trajectory=r['traj']
        if pilot: flags=controls(trajectory,key,roster)
        for m in trajectory:
            for c in m.get('tool_calls') or []:
                allraw[c.get('id')]+=1
        pairs,stats,p,o=project(trajectory,key,roster)
        need(stats['nonthink']==stats['position_matched'] and
             stats['all_retained_calls']==stats['tool_returns'] and
             stats['all_retained_calls']==stats['position_matched']+stats['excluded_think'],
             'incomplete trajectory')
        idx.ingest(key,tuple(pairs))
        aggregate.update(stats)
        proposals.update(p)
        returns.update(o)
        classes.append(digest([key,[(v.position,v.name,v.prior,v.response_ordinal) for v in pairs]]))
    # No tokens or content flow to result files.
    stats=dict(aggregate)
    stats.update(records=len(records),distinct_all_raw_ids=len(allraw),
                 distinct_nonthink_ids=len(proposals),file_id_possible_pairs=sum(
                     n*returns[k] for k,n in proposals.items()),
                 projection_commitment=digest(sorted(classes)),source_blob=oid,
                 physical_attempts_witnessed=0,authorized_dispatches_witnessed=0,
                 verified_task_outcomes_attributed=0,propensities_witnessed=0)
    total=idx.counts.copy()
    n=0
    removed=0
    descendants=0
    # Reconstruct other-source contributions from disjoint prefix/suffix partitions.
    left=[Counter()]
    right=[Counter()]
    table=list(idx.mapping.items())
    for (_,before),(_,after) in zip(table,reversed(table)):
        left.append(left[-1]+Counter(p.name for p in before))
        right.append(right[-1]+Counter(p.name for p in after))
    for j,(source,pairs) in enumerate(table):
        outside=left[j]+right[len(table)-1-j]
        need(outside+Counter(p.name for p in pairs)==total,'partition')
        # Sparse suffix-removal trials independently rescan the retained prefix.
        for k,p in enumerate(pairs):
            tmp=Index()
            tmp.ingest(source,pairs)
            tmp.counts=total.copy()
            changed=tmp.withdraw(source,p.position)
            need(changed==len(pairs)-k and tmp.withdraw(source,p.position)==0,'closure')
            tmp.ingest(source,pairs)
            fresh=outside.copy()
            fresh.update(z.name for z in pairs[:k])
            fresh_keys=[z.key() for z in pairs if z.position<tmp.bound[source]]
            need(tmp.counts==fresh and fresh_keys==[z.key() for z in pairs[:k]],'withdrawal')
            n+=1
            descendants+=changed-1
        tmp=Index()
        tmp.ingest(source,pairs)
        tmp.counts=total.copy()
        need(tmp.withdraw(source,0)==len(pairs) and tmp.counts==outside,'source removal')
        removed+=1
    stats.update(retractions=n,source_removals=removed,additional_pairs_quarantined=descendants)
    if pilot:stats['controls']=flags
    return stats


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo',type=Path)
    p.add_argument('--pilot',action='store_true')
    args=p.parse_args()
    need(git(args.repo,'rev-parse',COMMIT+':tau_bench/agents/tool_calling_agent.py').decode().strip()
         =='f8cfdbac52d24d2323e923cdb25e6b667d4db9f8','reference reader')
    names=['gpt-4o-airline'] if args.pilot else list(PINS)
    report={n:analyze(args.repo,n,args.pilot) for n in names}
    print(json.dumps(report,sort_keys=True,indent=2))

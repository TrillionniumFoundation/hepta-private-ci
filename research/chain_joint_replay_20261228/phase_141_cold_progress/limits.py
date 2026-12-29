"""Finite arithmetic only. No tensor, payload, storage operation or clock."""
import json

SLOTS=6
ORDINARY=8
COLD=32
N=128
W=1<<20
SMALL=2*W
DBMIN=8*W


def require(test,what):
    if not test:
        raise ValueError(what)


def fits_source(plan,n,payload,header,db_limit,chunks,manifests,logical):
    """Scheduling predicate only, not commit permission."""
    return (plan and ORDINARY<n<=N and payload<=SMALL and db_limit>=DBMIN and
            chunks>=n and manifests>=1 and logical>=payload+header+32*(1+n))


def stage(words,cap):
    """Count/byte boundaries at each successful stage and after final flush.
    Words are abstract header+wire charges, never encoded or passed to the cache.
    """
    require(cap in (8,16,32) and len(words)<=N,'scope')
    flushed=[]
    frontier=[]
    queued=total=0
    for pos,charge in enumerate(words,1):
        require(charge>0,'positive block')
        if charge>W-total and queued:
            flushed.append(queued)
            queued=total=0
        if charge>W:
            flushed.append(1)
        else:
            queued+=1
            total+=charge
            if queued==cap:
                flushed.append(queued)
                queued=total=0
        require(0<=queued<cap and 0<=total<=W and sum(flushed)+queued==pos,'queue conservation')
        frontier.append(pos-queued)
    if queued:
        flushed.append(queued)
    require(sum(flushed)==len(words),'final flush')
    return frontier,flushed


def admit(window,q):
    """Committed subgroups when exactly q consecutive additional words fit.
    No intervening writes, deadline, pager constraint or I/O interruption.
    """
    require(0<window<=COLD and 0<=q<=N,'admission range')
    if window>ORDINARY and q>=window:
        return [window]
    result=[]
    for cursor in range(0,window,ORDINARY):
        batch=min(ORDINARY,window-cursor)
        if batch>1 and q>=batch:
            result.append(batch)
            q-=batch
        else:
            for _ in range(batch):
                if not q:
                    return result
                result.append(1)
                q-=1
    return result


def quota_induction():
    """Every next window size after any feasible prefix; partition need not be fixed."""
    cases=0
    for n in range(1,COLD+1):
        for q in range(N+1):
            writes=admit(n,q)
            require(sum(writes)==min(n,q) and all(1<=x<=COLD for x in writes),'quota step')
            if q<n:
                require(all(x<=ORDINARY for x in writes),'partial quota path')
            cases+=1
    # Exhaust all remaining lengths up to N and remaining affordable prefix lengths.
    # Any partition's first window (including an oversized singleton) is allowed.
    done={(0,0):0}
    choices=0
    for n in range(1,N+1):
        for q in range(n+1):
            for k in range(1,min(n,COLD)+1):
                accepted=sum(admit(k,q))
                total=accepted if accepted<k else accepted+done[n-k,q-k]
                require(total==q,'partition induction')
                choices+=1
            done[n,q]=q
    return dict(local_cases=cases,length_budget_states=len(done),all_first_choices=choices)


def proof():
    checks=quota_induction()
    gap=0
    compared=0
    for n in range(9,N+1):
        # For equal 16 KiB chunks, before the final successful whole-object transaction.
        for k in range(n):
            gap=max(gap,ORDINARY*(k//ORDINARY))
            compared+=1
    require(gap==120,'source prefix')
    windows={}
    for cap in [ORDINARY,16,COLD]:
        # Uniform charge kept small enough to isolate the group-count decision.
        old,first=stage([26400]*N,ORDINARY)
        new,second=stage([26400]*N,cap)
        lag=[a-b for a,b in zip(old,new)]
        require(max(lag)==cap-ORDINARY and min(lag)==0,'aligned windows')
        windows[cap]=dict(max_uniform_lag=max(lag),max_pending_after_return=cap-1,
             rows_per_table=cap*SLOTS,logical_charge_bound=W+cap*SLOTS*64,
             flushes_for_128_small_words=len(second))
    # Abstract charge vectors exemplify the tight *scheduler* bounds.
    # No assumption that these are serialized lengths of an existing CRP1 catalog.
    mixed=[]
    for large,count,low,expected in ((126000,8,32,31),(105600,8,39,-7)):
        weights=[large]*count+[26400]*low
        old,left=stage(weights,8)
        new,right=stage(weights,32)
        require(old[-1]-new[-1]==expected,'mixed boundary')
        mixed.append(dict(abstract_first_eight=large,remaining_words=low,other_charge=26400,
            processed=len(weights),frontier_A=old[-1],frontier_B=new[-1],
            A_minus_B=expected,A_flushes_if_completed=left,B_flushes_if_completed=right))
    require(stage([W,W+1,W],32)==([0,2,2],[1,1,1]),'oversized single')
    # Compact source uses the same final prefix+payload ceiling as the old generic path.
    header=511
    need=SMALL+header+32*(N+1)
    args=[True,N,SMALL,header,DBMIN,N,1,need]
    require(fits_source(*args),'inclusive thresholds')
    changes=[(0,False),(1,8),(1,129),(2,SMALL+1),(4,DBMIN-1),(5,N-1),(6,0),(7,need-1)]
    for pos,bad in changes:
        row=args.copy()
        row[pos]=bad
        require(not fits_source(*row),'source thresholds')
    return dict(scope='arithmetic and finite states only',quantities='bytes, rows and complete words',
        quota=checks,max_source_key_bytes=32*(N+1),source_header_excluded_bound=SMALL+32*(N+1),
        source_progress_comparisons=compared,max_source_lag_at_16KiB_intermediate_cut=gap,
        source_threshold_examples=1+len(changes),cold_queue_cap=W,windows=windows,
        mixed_charge_witnesses=mixed,committed_gap_same_successful_stages=[-7,31],
        uniform_fast_path_expected_writer_batches=[
            dict(n=n,old_source=(n-1+7)//8+1,new_source=2,
                 old_words=(n+7)//8,new_words=(n+31)//32)
            for n in [65,128]])


if __name__=='__main__':
    print(json.dumps(proof(),sort_keys=True,indent=2))

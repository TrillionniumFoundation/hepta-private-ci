"""Post hoc exact prediction equivalence along the two independent edit directions."""
from hashlib import sha256
import numpy as np
from panel import WORK, ARMS, GATES, TASKS, check, classify, projected


def raw_at(p,axis,coefficient):
    # The two FP64 operations are deliberately distinct. The other axis is fully on.
    s=p.s[0].copy()
    t=np.where(p.axis==axis,coefficient,np.where(p.axis!=0,1.,0.))
    debit=t*s[:,WORK]
    s[:,WORK]-=debit
    return classify(s)


def first(s,predicate):
    # Map nonnegative binary64 [0,1] monotonically to uint64 bit patterns.
    lo=np.zeros(len(s),dtype="u8")
    hi=np.full(len(s),np.float64(1.).view("u8"),dtype="u8")
    def passing(bits):
        current=s.copy()
        current[:,WORK]-=bits.view("f8")*s[:,WORK]
        return predicate(classify(current))
    check(not passing(lo).any() and passing(hi).all())
    while np.any(hi-lo>1):
        mid=(hi+lo)//np.uint64(2)
        ok=passing(mid)
        lo=np.where(ok,lo,mid)
        hi=np.where(ok,mid,hi)
    check(not passing(lo).any() and passing(hi).all())
    return hi.view("f8")


def transitions(p):
    # For decreasing work score the only seven-way path is
    # WORK -> [tie/reject] -> unique remaining winner, with omissions.
    parent,child=p.ids[0][[0,-1]]
    changed=parent!=child
    check(np.all((~changed)|((parent==WORK)|(parent==-1))))
    check(np.all((~changed)|(child!=WORK)))
    table=[]
    start=np.flatnonzero(changed&(parent==WORK))
    if len(start):
        thresholds=first(p.s[0,start],lambda a:a!=WORK)
        table.extend((int(p.axis[i]),float(t),i,"leave_work") for i,t in zip(start,thresholds))
    end=np.flatnonzero(changed&(child!=-1))
    if len(end):
        thresholds=first(p.s[0,end],lambda a:a==child[end])
        table.extend((int(p.axis[i]),float(t),i,"enter_winner") for i,t in zip(end,thresholds))
    return table


def same_response(panels):
    older=panels[:2]
    target=panels[2]
    old_cuts={1:set(),2:set()}
    for p in older:
        for axis,t,i,kind in transitions(p):
            old_cuts[axis].add(t)
    changed=target.actions[ARMS[0],GATES[0]][0]!=target.actions[ARMS[0],GATES[0]][-1]
    cases=[]
    for axis,t,i,kind in transitions(target):
        if kind!="enter_winner" or not changed[i]:
            continue
        if t in old_cuts[axis]:
            continue
        low=max([0.]+[s for s in old_cuts[axis] if s<t])
        high=min([1.]+[s for s in old_cuts[axis] if s>t])
        left=(low+t)/2
        right=(t+high)/2
        if left==t:
            left=np.nextafter(t,0.)
        if right>=high:
            right=t
        check(low<=left<t<=right<=high)
        hashes={}
        for p in older:
            a,b=raw_at(p,axis,left),raw_at(p,axis,right)
            check(np.array_equal(a,b))
            hashes[p.name]=sha256(a.tobytes()).hexdigest()
        a,b=raw_at(target,axis,left),raw_at(target,axis,right)
        record=dict(axis=axis,previous_old_boundary_or_zero=low,next_old_boundary_or_one=high,
                    coefficients=[float(left),float(right)],activation=t,old_seven_hashes=hashes,
                    exact_old_count=sum(p.n for p in older),target_raw_differences=int((a!=b).sum()))
        for gate in (0,1):
            x=projected(a,target.flags,gate)
            y=projected(b,target.flags,gate)
            new=y!=x
            check(np.all(~new|((x==-1)&(y>=0))))
            if not gate:
                check(new[i])
            record[GATES[gate]]=dict(correct=int(np.sum(new&(y==target.y))),
                                     wrong=int(np.sum(new&(y!=target.y))),
                                     new_on_rest=int(np.sum(new&~target.support&~target.oos)),
                                     new_on_oos=int(np.sum(new&target.oos)))
        cases.append(record)
    check(cases)
    return dict(distinct_old_raw_thresholds={k:len(v) for k,v in old_cuts.items()},
                target_new_plain=int(changed.sum()),contrasts=cases)


def dyadic_check(panels):
    from panel import W
    t0,t1=3/64,27/512
    out={}
    for p in panels:
        x=p.s[0]
        phi=np.column_stack((x,x[:,WORK]*(p.axis==1),x[:,WORK]*(p.axis==2)))
        reads=[]
        for t in (t0,t1):
            w=W[3].copy()
            w[WORK,7]=-t
            s=phi@w.T
            check(np.array_equal(classify(s),raw_at(p,1,t)))
            check(np.array_equal(classify((w@phi[:,:,None])[:,:,0]),classify(s)))
            reads.append(s)
        a,b=map(classify,reads)
        z=dict(seven_digests=[sha256(y.tobytes()).hexdigest() for y in (a,b)],
               seven_differences=int((a!=b).sum()),
               score_rows_changed=int((reads[0][:,WORK]!=reads[1][:,WORK]).sum()),
               max_score_gap=float(np.max(abs(reads[0]-reads[1]))))
        if p is not panels[-1]:
            check(np.array_equal(a,b))
        for j,g in enumerate(GATES):
            u=projected(a,p.flags,j)
            v=projected(b,p.flags,j)
            change=u!=v
            z[g]=dict(new_correct=int(np.sum(change&(v==p.y))),
                      new_wrong=int(np.sum(change&(v!=p.y))),
                      new_on_rest=int(np.sum(change&~p.support&~p.oos)),
                      new_on_oos=int(np.sum(change&p.oos)),
                      outputs=[TASKS[k] for k in v[change] if k>=0])
        out[p.name]=z
    check(out[panels[-1].name]["plain"]["new_wrong"]==2)
    return dict(reserve_deduction=[t0,t1],screen_deduction=1,panels=out)

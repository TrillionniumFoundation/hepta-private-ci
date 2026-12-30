"""Post-hoc diagnostics for the frozen new-table cohort. No new arm or edits."""
from audit import data,partition,targets,marks,original,ROOT,json,need,io,tarfile,sha256,LOCK
from core import Request,compute,HEADS,Grid,Engine,digest,Counter

PIN='daac610e6e6f7397817c3297f690d4e00cd94c6f10451668aaed5a24fcf60a00'


def classify(system,g,q,rec):
    (role,at),n,problem=rec['clock']
    key='no_key_operation'
    if problem is None and role in ('max','min','difference'):
        before=compute(system.joint,q,g.h,g.types,g.index)[0]['edit']
        task=Request(q,g,before)
        selected=task.projection(role,at,False)
        j=task.sortkey(role,at,selected,False)
        key=g.keys[j][0]
    return key


def review():
    stored=(ROOT/'CONFIRM.json').read_bytes()
    need(sha256(stored).hexdigest()==PIN)
    report=json.loads(stored)
    need(report['lock']==sha256(LOCK).hexdigest())
    raw=original.SOURCE.read_bytes()
    need(sha256(raw).hexdigest()==original.PIN)
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as ar:
        prompts,tables,_,_=data(ar,False)
        prev,_,_,_=partition(prompts,tables,(set(),set(),set()))
        prompts,tables,_,sealed=data(ar,True)
        _,part,which,_=partition(prompts,tables,prev)
        need(part==report['partition'])
        m=Engine()
        out={k:[] for k in HEADS}
        events=[]
        kinds=[]
        cache={}
        for q,k in prompts:
            issue,h,rows=tables[k]
            need(issue is None)
            if k not in cache:cache[k]=Grid(h,rows)
            proposals,r=m.predict(q,cache[k])
            events.append(r)
            for a in HEADS:out[a].append(proposals[a])
            kinds.append(classify(m,cache[k],q,r))
        need(digest(events)==report['proposals']['decisions'])
        need(all(digest(y)==report['proposals']['answers'][a] for a,y in out.items()))
        truth,tag=targets(sealed,True)
        need(tag==report['targets'])
    right,_=marks(truth,out)
    losses=Counter()
    gained=Counter()
    interactions=Counter()
    harmful=Counter()
    beneficial=Counter()
    dated=Counter()
    for i in which:
        event,n,why=events[i]['clock']
        role=event[0]
        clock=right['clock'][i]
        old=right['edit'][i]
        deleted=right['no_filters'][i]
        raw=right['raw_filters'][i]
        misplaced=right['wrong_filters'][i]
        if kinds[i] in ('date','period'):
            dated['accepted']+=1
            dated['correct']+=clock
            dated['gain']+=clock and not old
            dated['loss']+=old and not clock
            dated[role]+=1
        if old and not clock:
            losses['count']+=1
            losses['filter_present']+=n>0
            losses['recovered_by_deletion']+=deleted
            losses['recovered_by_raw']+=raw
            losses['recovered_by_misplacement']+=misplaced
            losses['none_recovered']+=not (deleted or raw or misplaced)
            losses['also_lost_by_static']+=not right['static'][i]
            losses['also_lost_by_direct']+=not right['direct'][i]
        if clock and not old:
            gained['count']+=1
            gained['also_by_deletion']+=deleted
            gained['also_by_raw']+=raw
            gained['also_by_direct']+=right['direct'][i]
        if deleted and not clock:
            harmful[role]+=1
            interactions['harm_rejection']+=bool(why)
            interactions['harm_accepted']+=not why
            interactions['harm_old_hit']+=old
        if clock and not deleted:
            beneficial[role]+=1
            interactions['help_rejection']+=bool(why)
            interactions['help_accepted']+=not why
            interactions['help_old_hit']+=old
    summary=report['results']['unseen_deduplicated']
    need([sum(beneficial.values()),sum(harmful.values())]==summary['filtering']['none_to_clock'])
    need([gained['count'],losses['count']]==summary['arms']['clock'][4:])
    return dict(post_hoc=True,report=PIN,n=len(which),joint_loss=losses,joint_gain=gained,
                deletion_comparison=interactions,filter_harms=harmful,filter_helps=beneficial,
                calendar_keys=dated,external_actions=0,authority='DENY_ALL')


if __name__=='__main__':
    print(json.dumps(review(),sort_keys=True,indent=1))

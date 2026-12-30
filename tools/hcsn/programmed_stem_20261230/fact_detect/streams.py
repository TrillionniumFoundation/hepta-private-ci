"""All ordered distinct drifts with a 6- or 7-probe clean-world prelude."""
from pathlib import Path
from collections import Counter
from itertools import combinations
import copy,sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
from detector import Watch


def old_weights(senses,mode,rule):
    m=Inducer(1)
    env=World(senses)
    interact(m,env.act,mode,rule)
    ensure(words_match(m,env))
    return m


def full_check(m,world):
    # The three copies of each word identify all four rows and all their sums.
    # Cross-check every ordered three-, four- and five-action string as well.
    keep,out,other=m.batch(X)
    ensure(keep.all() and not other.any() and words_match(m,world))
    ensure(np.array_equal(out,np.array([world.score_target(w) for w in WORDS])))


def run_stream(initial,mode,old,new,start,stop,damage,policy,rebuild=False,repair_error=None):
    # Clock, old/new selection and substitutions belong to this simulator.
    # Watch sees none of them, only the observed y in reply().
    a,b=World(old),World(new)
    m=copy.deepcopy(initial)
    watcher=Watch(m,mode)
    expected=dict(watcher.probes)
    records=[]
    states=[]
    repairs=[]
    cumulative=0
    alarm=None
    seen_faults=0
    for t in range(stop):
        q=watcher.action()
        y=(a if t<start else b).act(q)
        z=example(q,y,damage.get(t))
        seen_faults+=int(y!=z)
        records.append((q,z))
        states.append(watcher.reply(z))
        # Independent history scan of the last five receipts and a frozen baseline.
        errors=sum(expected[p]!=w for p,w in records[-5:])
        goal='withdrawn' if errors>1 else ('hold' if errors else 'active')
        ensure(states[-1]==goal)
        if goal!='active':
            ensure(watcher.read((TOKENS[0],)) is None)
        if goal=='withdrawn':
            alarm=t
            ensure(m.k==24 and not m.W.any() and not m.log)
            if rebuild:
                repairs=watcher.rebuild(b.act,policy,repair_error)
                ensure(words_match(m,b) and watcher.state=='active')
            break
    ensure(seen_faults==len(damage))
    return alarm,states,repairs,m


def refusal(mode,policy,models):
    stable=Counter()
    over=Counter()
    width=4 if mode=='position' else 1
    for old,m in models.items():
        for err in [{}]+[{t:r} for t in range(12) for r in range(width)]:
            at,states,records,_=run_stream(m,mode,old,old,12,12,err,policy)
            stable['streams']+=1
            stable['withdrawals']+=int(at is not None)
            stable['held_streams']+=int('hold' in states)
            stable['held_probes']+=states.count('hold')
            stable['probes']+=len(states)
        for i,j in combinations(range(12),2):
            at,_,_,_=run_stream(m,mode,old,old,12,12,{i:0,j:0},policy)
            over['streams']+=1
            over['withdrawals']+=int(at is not None)
            ensure((at is not None)==(j-i<5))
    return dict(allowed=stable,two_errors=over)


def shifts(mode,policy,models):
    total=Counter()
    delays=Counter()
    opening=Counter()
    arity=4 if mode=='position' else 1
    sample=None
    for old_id,(old,m) in enumerate(models.items()):
        for new_id,new in enumerate(models):
            if old==new:continue
            for start in (6,7):
                # Every possible first false reply lies on the no-fault path
                # to its alarm. Later alternate choices use truthful feedback.
                faults=[{}]
                for fault in faults:
                    at,states,repair,post=run_stream(m,mode,old,new,start,start+5,
                                                  fault,policy,True)
                    ensure(at is not None and start<=at<start+5)
                    if not fault:
                        faults.extend({t:r} for t in range(at+1) for r in range(arity))
                    total['paths']+=1
                    total['no_fault']+=not fault
                    total['pre_change_error']+=int(bool(fault) and next(iter(fault))<start)
                    total['monitor_probes']+=len(states)
                    total['held_before']+=states[:start].count('hold')
                    total['repair_probes']+=len(repair)
                    total['verified_row_sets']+=int(words_match(post,World(new)))
                    total['retired_old']+=states.count('withdrawn')
                    delay=at-start+1
                    stale=states[start:].count('active')
                    delays[delay]+=1
                    opening[stale]+=1
                    if sample is None or delay>sample['delay']:
                        sample=dict(delay=delay,prelude=start,fault_slot=next(iter(fault),None),
                            before=m.W.tolist(),states=states,after=post.W.tolist(),
                            repair_steps=len(repair))
        if old_id in (5,11,17,23):print(mode,'anchors',old_id+1,total['paths'],flush=True)
    return dict(totals=total,alarm_delay=delays,stale_open_windows=opening,example=sample)


def repair_noise(mode,policy,models):
    # One preimage of each new mapping. Pre-alarm sensing here is clean.
    count=Counter()
    vals=list(models)
    for i,new in enumerate(vals):
        old=vals[i-1]
        choices=[{}]
        width=4 if mode=='position' else 1
        for err in choices:
            at,_,repairs,m=run_stream(models[old],mode,old,new,6,11,{},policy,True,err)
            ensure(at is not None)
            if not err:
                choices.extend({t:r} for t in range(len(repairs)) for r in range(width))
            else:ensure(next(iter(err))<len(repairs))
            full_check(m,World(new))
            count['paths']+=1
            count['verified_compositions']+=len(WORDS)
            count['max_steps']=max(count['max_steps'],len(repairs))
    return count


def score(mode):
    rule=synthesize(mode)
    models={w:old_weights(w,mode,rule) for w in worlds()}
    result=dict(stable=refusal(mode,rule,models),
                repair=repair_noise(mode,rule,models),
                drift=shifts(mode,rule,models))
    print(mode,result,flush=True)
    return result


if __name__=='__main__':
    ensure(sys.argv[1] in LIMIT)
    result=dict(lock=PIN,mode=sys.argv[1],report=score(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as f:
        f.write(json.dumps(result,sort_keys=True,indent=1)+'\n')

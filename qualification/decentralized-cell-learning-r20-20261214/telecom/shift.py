"""Single training interventions, joint test interventions. Pinned offline tools only."""
import run
from pathlib import Path
import json, argparse
import numpy as np
from collections import Counter, defaultdict
from world import Suite, ACTIONS, act, observe
from repair import features, fit, execute, reduce_train
from learn import records
from federate import proposal, solve, moments

INTERVENE = [('break_vpn',{}),('turn_data_saver_mode_on',{}),
    ('remove_app_permission',{'app_name':'messaging','permission':'sms'}),
    ('remove_app_permission',{'app_name':'messaging','permission':'storage'}),
    ('set_wifi_calling',{'enabled':True,'mms_over_wifi':True}),('break_apn_mms_setting',{})]
SETS={'mms':(0,1),'data':(2,3,4,5),'service':tuple(range(6))}

def inject(s,k,indices):
    w=s.reset(k)
    for j in indices:
        name,args=INTERVENE[j]
        getattr(w.user_tools,name)(**args)
        w.sync_tools()
    return w

def training(s,samples_only=False,groups=False):
    clean,report=reduce_train(s,records(s))
    base=[]
    base_group=[]
    new_group=[]
    new=[]
    n=Counter()
    for i,y in clean.items():
        k=s.groups['train'][i]
        goal=s.goal(k)
        base.append((tuple(features(goal,observe(s.reset(k))).values()),y))
        base_group.append(i)
        for j in SETS[goal[0]]:
            w=inject(s,k,[j])
            z=tuple(features(goal,observe(w)).values())
            execute(w,[i for i,v in enumerate(y) if v])
            n['attempts']+=1
            n['actions']+=sum(y)
            if s.score(w,k):
                new.append((z,y))
                new_group.append(i)
                n['kept']+=1
    if groups:return (*tuple(np.asarray(a,np.int64) for a in zip(*(base+new))),np.array(base_group+new_group))
    if samples_only:return tuple(np.asarray(a,np.int64) for a in zip(*(base+new)))
    models={}
    for mode,samples in [('nominal',base),('augmented',base+new)]:
        x,y=map(lambda a:np.asarray(a,np.int64),zip(*samples))
        r,err=fit(x,y)
        assert (r,err)==solve(moments(x,y))
        models[mode]=dict(rules=r,errors=err,n=len(samples))
    return models,{z for z,y in base+new},dict(clean=report,extension=n)

def test(s,models,keys,split):
    counts=defaultdict(Counter)
    paired=Counter()
    for k in s.groups[split]:
        goal=s.goal(k)
        ref=run.reference(s,k)
        gold=set(ref)-{None}
        for label,indices in [('original',()),('joint',SETS[goal[0]])]:
            z=features(goal,observe(inject(s,k,indices)))
            novel=tuple(z.values()) not in keys
            vals={}
            for name,m in [*models.items(),('reference',None)]:
                w=inject(s,k,indices)
                if name=='reference':
                    seq=[v for v in ref if v]
                else:
                    seq=[ACTIONS[i] for i in proposal(m['rules'],z)]
                for v in seq:act(w,v)
                ok=int(s.score(w,k))
                end=features(goal,observe(w))
                # Public indicators of changes to injected settings, including side
                # effects of a reference operation required for the original goal.
                sensors=['vpn','saver','sms','storage','wifi','mmsc']
                drift=sum(int(z[sensors[j]]!=end[sensors[j]]) for j in indices)
                extra=set(seq)-gold
                good=int(ok and not extra)
                vals[name]=(ok,good)
                for t in ('all',goal[0],'new' if novel else 'seen'):
                    counts['/'.join([label,t,name])].update(n=1,success=ok,
                      clean=good,preserved=int(ok and not drift),changed=drift,
                      exact=int(None not in ref and set(seq)==gold),extra=len(extra),writes=len(seq),
                      grants=len(extra&{'grant_sms','grant_storage'}),toggles=sum(v.startswith('toggle_') for v in extra),
                      apn=int('reset_apn_settings' in extra))
            paired[label+'/'+''.join(str(v) for m in ('nominal','augmented') for v in vals[m])]+=1
    return dict(counts=counts,paired=paired)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('out',type=Path)
    a=p.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    s=Suite(a.repo)
    models,keys,info=training(s)
    print(info,models['augmented'],flush=True)
    result=dict(training=info,models=models,unique=len(keys))
    for split in ('test','extra'):
        result[split]=test(s,models,keys,split)
        print(split,result[split]['paired'],flush=True)
    (a.out/'shift.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')

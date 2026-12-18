"""Execute the same native policy across one possible observation barrier."""
import run
from collections import defaultdict, Counter
from pathlib import Path
import argparse, json, tempfile
from world import Suite, ACTIONS, LINE, act, observe
from lower import compiler, export, D
from repair import features

def device(w,goal,fn):
    used=0
    def ask(name,*args):
        nonlocal used
        used+=1
        ret=getattr(w.user_tools,name)(*args)
        w.sync_tools()
        return ret
    line=w.tools.get_details_by_id(LINE['line_id'])
    used+=1
    w.sync_tools()
    if str(line.status)!='LineStatus.ACTIVE':
        return [],used
    net=ask('check_network_status')
    seq=[]
    if 'SIM Card Status: missing' in net:
        # The classifier must actually propose a reseat for this sensor state.
        # This bit depends only on missing, active and locked, verified by
        # the complete table. Other coordinates are don't-cares at this point.
        keys=fn(1<<1 | 1<<19)
        assert keys>>ACTIONS.index('reseat_sim_card')&1
        seq=['reseat_sim_card']
        act(w,seq[0])
        net=ask('check_network_status')
    if 'SIM Card Status: active' not in net:
        return seq,used
    # Only necessary inputs of the learned rules. The status of the SIM
    # has already been resolved with the combined network read.
    u=w.tools.get_data_usage(**LINE)
    used+=1
    w.sync_tools()
    data={'check_sim_status':'active','check_network_status':net,
          'line':(line.roaming_enabled,str(line.status)),
          'exhausted':u['data_used_gb']>=u['data_limit_gb']+u['data_refueling_gb']}
    for name in ('check_network_mode_preference','check_data_restriction_status',
                 'check_wifi_calling_status','check_vpn_status','check_apn_settings'):
        data[name]=ask(name)
    data['check_app_permissions']=ask('check_app_permissions','messaging')
    x=features(goal,data)
    mask=fn(sum(int(b)<<i for i,b in enumerate(x.values())))
    todo=[k for i,k in enumerate(ACTIONS) if mask>>i&1]
    assert not set(seq)&set(todo)
    if len(seq)+len(todo)<=12:
        for name in todo:
            act(w,name)
        seq+=todo
    return seq,used

def measure(s,fn,split):
    totals=Counter()
    groups=defaultdict(Counter)
    for k in s.groups[split]:
        w=s.reset(k)
        goal=s.goal(k)
        before=json.dumps([goal,observe(w)],sort_keys=True)
        w=s.reset(k)
        seq,n=device(w,goal,fn)
        ok=s.score(w,k)
        ref=run.reference(s,k)
        targets=set(ref)-{None}
        totals.update(total=1,success=int(ok),exact=int(None not in ref and targets==set(seq)),
                      reads=n,writes=len(seq),extra=len(set(seq)-targets),abstained=int(not seq),
                      miss=len(targets-set(seq)),problem_writes=(1-int(ok))*len(seq))
        groups[before][(ok,tuple(seq))]+=1
    totals['mixed_first_read']=sum(len(set(v for v,q in c))>1 for c in groups.values())
    return totals

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('hepta')
    p.add_argument('out',type=Path)
    a=p.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    s=Suite(a.repo)
    profile,src=export(json.loads((D/'evidence/policy.json').read_bytes()))
    assert src==(D/'evidence/student.hia').read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        fn,sha=compiler(a.hepta,tmp)(tmp/'student.so',src)
        out={k:measure(s,fn,k) for k in ('train','test','extra')}
        print(out,flush=True)
        (a.out/'staged.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')

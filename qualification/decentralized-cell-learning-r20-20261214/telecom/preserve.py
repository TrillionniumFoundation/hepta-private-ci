"""A separate expanded simulator action space, post hoc. The frozen 14-way protocol stays unchanged."""
from lower import compiler,D
from stage import device
from shift import inject, SETS
from world import Suite
from pathlib import Path
from collections import Counter
import argparse,json,tempfile,hashlib

def execute(s,k,fn,perturbed):
    goal=s.goal(k)
    assert goal[0]=='service'
    w=inject(s,k,SETS['service'] if perturbed else ())
    # The marked context comes from the original public read.
    settings=w.user_tools.check_apn_settings()
    w.sync_tools()
    special='Name: broken' in settings and 'Not Set' in settings
    seq,n=device(w,goal,fn)
    base=int(s.score(w,k))
    after=w.user_tools.check_apn_settings()
    drift=('Not Set' in settings)!=('Not Set' in after)
    replace=special and 'reset_apn_settings' in seq
    new=w
    if replace:
        # Replay the learned plan on a fresh twin. Pass only publicly visible
        # fields and pin the remaining fields to the simulator's defaults.
        new=inject(s,k,SETS['service'] if perturbed else ())
        from world import act
        for name in seq:
            if name=='reset_apn_settings':
                new.user_tools.set_apn_settings({'apn_name':'internet','mmsc_url':None})
                new.sync_tools()
            else:
                act(new,name)
    status=new.user_tools.check_apn_settings()
    drift2=('Not Set' in settings)!=('Not Set' in status)
    final=int(s.score(new,k))
    return Counter(n=1,base=base,extended=final,base_drift=int(drift),extended_drift=int(drift2),
         changed_action=int(replace),lost=int(final<base),won=int(final>base))

def main(s,fn):
    rows={}
    for split in s.groups:
        for perturb in (False,True):
            t=Counter()
            for k in s.groups[split]:
                if s.goal(k)[0]=='service':
                    t.update(execute(s,k,fn,perturb))
            rows[split+('/joint' if perturb else '/original')]=dict(t)
    return rows
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('hepta')
    p.add_argument('out',type=Path)
    a=p.parse_args()
    with tempfile.TemporaryDirectory() as t:
        tmp=Path(t)
        fn,d=compiler(a.hepta,tmp)(tmp/'merged.so',(D/'evidence/merged.hia').read_bytes())
        result=main(Suite(a.repo),fn)
        a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
        print(result)

"""Development metric only, no evaluation-split access."""
import os,sys,json,hashlib
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from blank_settle import bounded
import blank_route_check as chk
import blank_path as bp
import math

def run(train,blocks,hcsn):
    sys.path[:0]=[str(blocks),str(hcsn)]
    import world_data as wd,world_parser as wp
    g=wp.read(blocks/'role_direct.json')
    def act(row,gt,c):
        cmd=wp.direct(bp.top_plan(row,g,True) if row['decoration']=='blank'else wp.plan(row,g,'field'))
        base=bp.transport(row,cmd,'contact')
        cur,proposal=bounded(row,cmd)
        check=chk.check(row,proposal,cur,'contact')
        c['n']+=1;c['accepted_base']+=base['accepted']
        if base['accepted']:assert cur==base and cmd==proposal
        if not cur['accepted']:
            c['refused']+=1;c[cur['reason']]+=1
            return row['board'],False
        assert check['full_sweep_clear']and cur['command'][0]==cmd[0]
        assert max(abs(proposal[k]-cmd[k])for k in (1,3))<=.1*row['side']+1/128
        i,*p=cur['command']
        hit=bool(gt['valid']and i==gt['slot']and math.dist(p,gt['point'])<=row['side'])
        repaired=proposal!=cmd
        c.update(accepted=1,shift=repaired,joint=hit,gain_here=hit and repaired,wrong_here=(not hit)and repaired)
        return bp.consume(row,cur),hit
    receipt={}
    for group in ('Random','Version2','MNIST'):
        a=Counter();b=Counter()
        for scene in wd.group_rows(train,group,'train'):
            x=scene['initial'];ok=True
            for step in scene['steps']:
                for r in step['rows']:act(r,step['gold'],a)
                if scene['complete']:
                    row=dict(step['rows'][0],board=x)
                    x,hit=act(row,step['gold'],b);ok&=hit
            if scene['complete']:b.update(worlds=1,exact=int(ok))
        receipt[group]=dict(single=a,rollout=b)
    receipt['hashes']={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in [Path(__file__),Path(bp.__file__),Path(chk.__file__),Path(__file__).with_name('blank_settle.py')]}
    return receipt
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))

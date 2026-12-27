"""Check recorded claims and repeat the two SDK suites."""
import subprocess,sys,json
from importlib.metadata import version
from pathlib import Path
from collections import Counter
from world import task_set,distance,step,direct,OPS,N
D=Path(__file__).resolve().parent
def check(b):
    if not b:raise ValueError('verification')
def verify():
    for x in (D/'requirements.txt').read_text().splitlines():
        name,v=x.split()[0].split('==')
        check(version(name)==v)
    for s in range(N):
        for k in OPS:check(direct(s,step(s,k))==k)
    check(Counter(distance(*t) for t in task_set())=={2:96,3:64,4:16})
    z=json.loads((D/'RESULT.json').read_text())
    check(sum(p['reads'] for p in z['native'].values())==z['total_native_evaluation_calls']==1856)
    for p in z['native'].values():check(p['host_O']+p['host_L']==p['reads'])
    check(z['native']['joint_O_first']['path_digest']==z['native']['joint_L_first']['path_digest'])
    check(z['heads']['withdraw_L']==z['heads']['O'] and z['heads']['withdraw_O']==z['heads']['L'])
    check(z['heads']['combined']==z['heads']['renew_L'])
    q=json.loads((D/'WAITERS.json').read_text())
    check(sum(t['credited'] for t in q.values())==4)
    for t in q.values():
        if 'by_host' not in t:continue
        check(t['physical']==1 and t['credited']<=1)
        other='O' if t['producer']=='L' else 'L'
        check(not t['by_host'][other]['credited'])
    opts=['-S'] if sys.flags.no_site else []
    for script in ('waiters.py','experiment.py'):
        subprocess.run([sys.executable,'-B',*opts,script],cwd=D,check=True)
    print('ok',z['versions'])
if __name__=='__main__':verify()

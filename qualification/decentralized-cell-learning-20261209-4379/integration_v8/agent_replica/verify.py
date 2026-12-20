"""Check recorded structure and repeat all real process-level scenarios."""
import sys,subprocess,statistics,math,json
from pathlib import Path
from collections import defaultdict
from common import HERE,need

def validate():
    frozen=json.loads((HERE/'RESULT.json').read_text())
    x=frozen['steps']
    need(x[-1]['active']==x[-2]['active']==0,'terminal')
    need(x[-3]['digest']==x[-4]['digest'] and x[-3]['active']!=x[-4]['active'],'head witness')
    need(frozen['source']['adds']==9 and frozen['source']['withdrawals']==3,'fixture')
    m=json.loads((HERE/'TIMING.json').read_text())
    durations=defaultdict(list)
    for run in m:
        need(len(run['worker_rpc'])==2,'process count')
        for w in run['worker_rpc']:
            for k,dt in w:durations[k].append(dt/1e6)
    need(len(m)==5 and len(durations['prepare'])==115 and len(durations['commit'])==105,'samples')
    flags=['-S'] if sys.flags.no_site else []
    subprocess.run([sys.executable,'-B',*flags,'exercise.py'],cwd=HERE,check=True)
    print('recorded median elapsed ms',statistics.median(t['elapsed_ns']/1e6 for t in m))
    for k,x in sorted(durations.items()):
        print(k,len(x),statistics.median(x),sorted(x)[math.ceil(.95*len(x))-1])
if __name__=='__main__':validate()

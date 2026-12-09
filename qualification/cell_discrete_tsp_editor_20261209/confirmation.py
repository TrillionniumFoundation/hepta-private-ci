import gzip
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

from practical import probe,timed
from task import Graph,plain,seed,sha,solve

COMMIT='474453231bc05221d7dc23b4a245fa2b0dd9cd49691f63518cee49f9dd23d6dc'
def run(salt,frozen,external):
    assert len(bytes.fromhex(salt))==32 and hashlib.sha256(bytes.fromhex(salt)).hexdigest()==COMMIT
    starts=time.monotonic_ns();cpu=time.process_time_ns();rows=[]
    from resource import getrusage,RUSAGE_CHILDREN
    initial_children=getrusage(RUSAGE_CHILDREN)
    for i in range(96):
        g=Graph(salt,'confirmation',i);li=(i//8+i//4%2+i%4)%4;l=frozen['final'][li];q=frozen['q'];gate=frozen['gate']
        configs={'fixed':(q,'fixed',0,0),'ordinary':(q,*frozen['ordinary']),
                 'seed_all':(q,'editor',12,1),'ancestry_all':(q,'editor',l['ancestor'],1),
                 'rec_all':(q,'editor',l['recursive'],1),'ordinary_search_all':(q,'editor',l['ordinary_search'],1),
                 'ancestry_gate':(q,'editor',l['ancestor'],gate),'rec_gate':(q,'editor',l['recursive'],gate)}
        roles=[*configs,'any_ordinary','any_rec','or_gls']
        roles.sort(key=lambda name:seed('order',i,name))
        result={}
        for role in roles:
            if role in configs:
                v=solve(g,*configs[role],['confirmation',i,'dispatch'])
                # Fixed work budget within the same wall ceiling; charged common setup.
                v['deadline_ok']=v['elapsed_ns']+g.setup_ns<=250_000_000
                if not v['deadline_ok']:
                    v['late_L']=v['L'];v['late_tour']=v['tour'];v['L']=g.l0;v['tour']=g.initial
            elif role=='or_gls' and not external['ok']:
                v=dict(L=g.l0,tour=g.initial,status='external_unavailable',error=external['error'],work=None)
            else:
                conf=configs['ordinary'] if role=='any_ordinary' else configs['rec_all']
                v=timed(g,role,conf,['confirmation',i,'wall'])
            v['tour']=bytes(v['tour']).hex()
            result[role]=v
        rows.append(dict(i=i,lineage=li,n=g.n,family=g.family,coordinates_sha=g.digest,initial=bytes(g.initial).hex(),
                         L0=g.l0,setup_ns=g.setup_ns,order=roles,outputs=result))
    after=getrusage(RUSAGE_CHILDREN)
    return dict(ok=True,salt_hex=salt,commitment=COMMIT,frozen_sha=sha(frozen),py=platform.python_version(),
                external=external,rows=rows,parent_wall_ns=time.monotonic_ns()-starts,parent_cpu_ns=time.process_time_ns()-cpu,
                child_user_cpu_s=after.ru_utime-initial_children.ru_utime,child_system_cpu_s=after.ru_stime-initial_children.ru_stime)
if __name__=='__main__':
    content=json.loads(Path('deploy.json').read_text())
    assert sha(content['frozen'])==content['frozen_sha']
    import os
    import time
    available=sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0,{available[0]})
    assert os.sched_getaffinity(0)=={available[0]}
    before_probe=time.perf_counter_ns()
    try:
        metadata=probe()
        assert metadata['version']=='9.15.6755'
        external={'ok':True,**metadata}
    except (AssertionError,ImportError,OSError) as e:
        import traceback
        external={'ok':False,'error':traceback.format_exc()}
    external['single_cpu_affinity']=available[0]
    external['available_cpu_count']=len(available)
    external['probe_ns']=time.perf_counter_ns()-before_probe
    output=run(content['salt_hex'],content['frozen'],external)
    Path('tsp-confirmation.json.gz').write_bytes(gzip.compress(plain(output),mtime=0))
    print('finished',len(output['rows']),output['external']['ok'],flush=True)

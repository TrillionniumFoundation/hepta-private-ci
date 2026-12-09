import base64
import gzip
import hashlib
import json
import platform
import sys
import time
import traceback
from pathlib import Path
from metric import SparseGraph,investigation,live
from task import plain,sha

HERE=Path(__file__).resolve().parent
PLAN=json.loads((HERE/'PLAN.json').read_bytes())
def main():
    salt=(HERE/'salt.hex').read_text().strip()
    assert len(bytes.fromhex(salt))==32 and hashlib.sha256(bytes.fromhex(salt)).hexdigest()==PLAN['salt_commitment']
    external={'ok':False,'schema':'metric-feedback-v1','salt':salt,'salt_commit':PLAN['salt_commitment'],'python':platform.python_version(),'rows':[]}
    wall=time.monotonic();cpu=time.process_time();stage='setup';i=-1;count=0;diagnostic=0;live_charge=0
    try:
        for i in range(48):
            stage='metric';g=SparseGraph(salt,i);key=['metric-protected',i,'dispatch']
            row=dict(i=i,family=g.family,n=g.n,edges=g.edges,cycles=g.cycles,bridges=g.bridges,graph_sha=g.digest,
                     opt=g.opt,initial=bytes(g.initial).hex(),L0=g.l0,metric_setup_ns=g.setup_ns)
            stage='deploy';outs=live(g,key)
            live_charge+=sum(x['cost'][0] for x in outs);row['live']=outs;row['sealed_live_sha']=sha(outs)
            stage='diagnostic';h=investigation(g,key);row['diagnosis']=h
            diagnostic+=h['prefix_cost'][0]+sum(rec[1][0] for branch in h['probes'] for rec in branch)
            external['rows'].append(row);count+=1
            if count%6==0:print('sealed_graphs',count,'live_attempts',live_charge,'diagnostic_attempts',diagnostic,flush=True)
        assert count==48 and live_charge==5505024 and diagnostic==970752
        external['ok']=True
    except BaseException:
        external.update(failure=traceback.format_exc(),failure_stage=stage,failure_graph=i)
    external.update(completed_graphs=count,complete_phase_attempts=live_charge+diagnostic,completed_live_attempts=live_charge,
                    completed_diagnostic_attempts=diagnostic,cpu_s=time.process_time()-cpu,wall_s=time.monotonic()-wall)
    b=gzip.compress(plain(external),mtime=0);assert len(b)<512*1024
    (HERE/'metric-science.json.gz').write_bytes(b)
    brief={k:v for k,v in external.items() if k not in ('rows','salt')}
    brief.update(packet_sha=hashlib.sha256(b).hexdigest(),bytes=len(b))
    print(json.dumps(brief,sort_keys=True),flush=True)
    return 0 if external['ok'] else 1
if __name__=='__main__':sys.exit(main())

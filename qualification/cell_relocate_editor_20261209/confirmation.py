"""Only read a bound frozen policy and the independently released protected salt."""
import gzip,hashlib,json,sys,time,traceback
from pathlib import Path
from domain import Graph,compile_table,enc,sha,solve

ROOT=Path(__file__).resolve().parent
ROLES=['self','ancestor','ordinary_search','ignored_fitness','compiled','shadow','ordinary','pure2','pureR','greedy','vnd']


def main():
    plan=json.loads((ROOT/'PLAN.json').read_bytes());f=json.loads((ROOT/'FROZEN.json').read_bytes())
    assert sha(f)==(ROOT/'FROZEN.sha256').read_text().strip()
    salt=(ROOT/'salt.hex').read_text().strip()
    assert len(bytes.fromhex(salt))==32 and hashlib.sha256(bytes.fromhex(salt)).hexdigest()==plan['salt_commit']
    start=time.monotonic();cpu=time.process_time();rows=[];stage='table';i=-1
    active=None;outputs={}
    result=dict(ok=False,roles=ROLES,salt=salt,commitment=plan['salt_commit'],frozen=f,frozen_sha=sha(f),rows=rows)
    try:
        lookup,code_cost=compile_table();result['compile_cost']=code_cost
        for i in range(64):
            outputs={};active=None;stage='graph';g=Graph(salt,i);li=(i//8)%4;q=f['q'];e=f['tips'][li]
            key=['reloc-v1','protected',i];outputs={};stage='solve'
            # Neutralize a fixed late/early arm position across graphs.
            sequence=ROLES[i%len(ROLES):]+ROLES[:i%len(ROLES)]
            for role in sequence:
                if role in ('self','ancestor','ordinary_search','ignored_fitness'):cfg=('edit',q,e[role])
                elif role in ('compiled','shadow'):cfg=(role,q,e['self'])
                else:cfg=f['champions'][role]
                mode,qq,param=cfg
                meter={};active=[role,qq,mode,param,meter]
                outputs[role]=solve(g,qq,mode,param,key,td=lookup,meter=meter);active=None
            a,b=outputs['self'],outputs['compiled'];assert {k:v for k,v in a.items() if k!='wall_ns'}=={k:v for k,v in b.items() if k!='wall_ns'}
            rows.append(dict(i=i,lineage=li,n=g.n,family=g.family,gsha=g.gsha,L0=g.l0,initial=bytes(g.initial).hex(),
                             setup_ns=g.setup_ns,order=sequence,outputs=outputs))
            if (i+1)%8==0:print('sealed_graphs',i+1,flush=True)
        assert len(rows)==64 and len(ROLES)==11
        result['ok']=True
    except BaseException:
        if active and 'work' in active[-1]:active[-1]['work']=list(active[-1]['work'])
        result.update(failure=traceback.format_exc(),failed_graph=i,stage=stage,current_graph_finished=outputs,current_arm=active)
    result.update(completed=len(rows),cpu_s=time.process_time()-cpu,wall_s=time.monotonic()-start,
                  all_counters=[sum(z['work'][k] for row in rows for z in row['outputs'].values()) for k in range(12)])
    (ROOT/'confirmation.json.gz').write_bytes(gzip.compress(enc(result),mtime=0))
    print(json.dumps({k:v for k,v in result.items() if k not in ('rows','frozen','salt')},sort_keys=True),flush=True)
    return 0 if result['ok'] else 1


if __name__=='__main__':sys.exit(main())

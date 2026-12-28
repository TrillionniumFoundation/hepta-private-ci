"""Recompute co-occurrence on all frozen branch heads, without a checkout per commit."""
import csv,hashlib,json,subprocess,sys
from pathlib import Path
from functools import lru_cache
HERE=Path(__file__).resolve().parent
HEPTA=dict(cell='codex-rs/hepta-neuron/src/cell.rs',roles='codex-rs/hepta-neuron/src/cell_roles.rs',
    route='codex-rs/hepta-intelligence/src/cell_circuit_route.rs',
    memory='codex-rs/hepta-memory-retrieval/src/memory_cell.rs',
    split='codex-rs/hepta-agentd/src/cell_split_owner.rs',
    hia='research/cell-r10/hia/input/hia_sources.zip',
    population='scripts/hepta_cells/population.py',program='scripts/hepta_cells/improvement_program.py',
    language='scripts/hepta_cells/hia_component.py')
CHAIN=dict(ledger='scripts/dev_clustered_usefulness.py',tests='scripts/test_dev_clustered_usefulness_v2.py',
    checker='formal/pon-nakamoto-v1/joint_production_tail_v1.py',
    consensus='trillionnium/crates/trnm-pon-node/src/consensus.rs',lock='trillionnium/Cargo.lock',
    hia='hia/platform/worker_ingress_flush_update/qualify.py')

def table(name,repo,paths):
    tips=list(csv.DictReader((HERE/'updated'/(name+'_tips.csv')).open()))
    assert tips[0]['ref']=='refs/heads/main'
    names={v for path in paths.values() for v in path.split('/')}
    cmd=['git','--no-lazy-fetch','-C',repo,'cat-file','--batch']
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        @lru_cache(None)
        def sub(tree):
            proc.stdin.write((tree+'\n').encode())
            proc.stdin.flush()
            a,t,n=proc.stdout.readline().split()
            body=proc.stdout.read(int(n))
            assert t==b'tree' and a.decode()==tree and proc.stdout.read(1)==b'\n'
            assert hashlib.sha1(t+b' '+n+b'\0'+body).digest().hex()==tree
            i=0
            result={}
            while i<len(body):
                j=body.index(0,i)
                m,key=body[i:j].split(b' ',1)
                key=key.decode('utf8','surrogateescape')
                if key in names:result[key]=(m,body[j+1:j+21].hex())
                i=j+21
            assert i==len(body)
            return result
        def find(tree,path):
            mode=b'40000'
            for s in path.split('/'):
                if mode!=b'40000' or s not in sub(tree):return None
                mode,tree=sub(tree)[s]
            return tree if mode in [b'100644',b'100755'] else None
        data={k:[find(row['tree'],path) for row in tips] for k,path in paths.items()}
        proc.stdin.close()
        assert proc.wait()==0
    return {k:dict(path=paths[k],heads=sum(bool(x) for x in v),blobs=len(set(v)-{None}),main=v[0],
       pair={j:sum(bool(x and y) for x,y in zip(v,z)) for j,z in data.items()}) for k,v in data.items()}
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(dict(hepta=table('hepta',sys.argv[1],HEPTA),chain=table('chain',sys.argv[2],CHAIN)),indent=2,sort_keys=True))

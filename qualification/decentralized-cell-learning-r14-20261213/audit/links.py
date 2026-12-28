"""Count actual path co-occurrence per branch tip without combining incompatible heads."""
import csv
import gzip
import subprocess
import sys
import json
from collections import Counter
from pathlib import Path
from functools import cache

D = Path(__file__).resolve().parent
FILES = dict(hepta=[
    'codex-rs/hepta-agentd/src/native_terminal_capture.rs',
    'codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs',
    'codex-rs/hepta-neuron/src/head_learning_contract.rs',
    'codex-rs/hepta-neuron/src/cell_head.rs',
    'codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs',
    'codex-rs/hepta-intelligence/src/cell_circuit_route.rs',
    'codex-rs/hepta-automation/src/circuit_v2.rs',
    'codex-rs/hepta-agentd/src/intelligence_learning_host.rs',
    'codex-rs/hepta-learning-ledger/src/input_reservation_writer.rs',
    'codex-rs/hepta-neuron/src/cell_edge_selection.rs',
    'codex-rs/hepta-intelligence-eval/src/structural_comparison.rs',
], chain=[
    'formal/pon-nakamoto-v1/joint_consensus_qualification.py',
    'formal/pon-nakamoto-v1/reward_budget_oracle.py',
    'scripts/ci/chain_hepta_qualification.py',
    'scripts/dev_clustered_usefulness.py',
    'scripts/dev_retained_panel_ledger.py',
    'integrations/hepta-selected-cell-source-v1/README.md',
    'integrations/hepta-selected-cell-source-v1/tests/durable_revocation.rs',
])


def tally(repo):
    pipe = subprocess.Popen(['git','--no-lazy-fetch','-C',repo,'cat-file','--batch'],
                            stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    names = {z for path in FILES[repo] for z in path.split('/')}
    @cache
    def children(oid):
        pipe.stdin.write((oid+'\n').encode())
        pipe.stdin.flush()
        h=pipe.stdout.readline().split()
        assert h[:2]==[oid.encode(),b'tree']
        data=pipe.stdout.read(int(h[2]))
        assert pipe.stdout.read(1)==b'\n'
        j=0
        result={}
        while j<len(data):
            i=data.index(b'\0',j)
            name=data[j:i].split(b' ',1)[1].decode('utf-8','replace')
            if name in names:
                result[name]=data[i+1:i+21].hex()
            j=i+21
        return result
    def find(root,path):
        for part in path.split('/'):
            root=children(root).get(part)
            if root is None:
                break
        return root
    counts=Counter()
    versions={f:set() for f in FILES[repo]}
    seen=set()
    for row in csv.DictReader((D/(repo+'_tips.csv')).open()):
        if row['commit'] in seen and row['ref']!='refs/heads/main':
            continue
        seen.add(row['commit'])
        hits = [find(row['tree'],f) for f in FILES[repo]]
        for f,v in zip(FILES[repo],hits):
            if v:
                versions[f].add(v)
        mask=''.join('1' if v else '0' for v in hits)
        counts[mask]+=1
        if row['ref']=='refs/heads/main':
            main=mask
    assert len(seen)==sum(counts.values())
    pipe.stdin.close()
    assert pipe.wait()==0
    return dict(paths=FILES[repo], main=main, distinct_commits=len(seen),
                distinct_blobs=[len(v) for v in versions.values()],
                hits=[sum(n for k,n in counts.items() if k[j]=='1') for j in range(len(hits))],
                max_together=max(k.count('1') for k in counts),patterns=counts)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    print(json.dumps({repo:tally(repo) for repo in FILES},indent=2,sort_keys=True))

"""Materialize historic readout versions from evidence in memory only.
This does not open an Owner, reinstate a revoked lease, or grant deployment.
"""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from lease_setup import HERE,need,sha,MODEL
from edit_data import initial,PINS
from edit_ledger import hashjson

EVIDENCE='37b69249ff5e85e0a9f48fec9270068806d66d730d19a7c5aee517c34cb11b6e'
def reconstruct(parent,lease_root=HERE.parent):
    raw=(HERE/'loop_results.json').read_bytes()
    need(sha(raw)==EVIDENCE and parent.identity==MODEL,'receipt input')
    evidence=json.loads(raw)
    name='memory_weights.json'
    seed=(Path(lease_root)/name).read_bytes()
    need(sha(seed)==PINS[name],'seed')
    trajectory=[initial(parent,json.loads(seed))]
    chain='0'*64
    for step,record in enumerate(evidence['stages'],1):
        p=record['recompute']
        need(hashjson(p)==record['pre_holdout_commit'] and p['active_parent']==trajectory[-1].identity,'plan')
        for event in record['evaluation']:
            chain=hashjson(dict(previous=chain,stage=step,decision=event))
        candidates=[x['id'] for x in record['evaluation']if x['accepted'] and x['owner']=='accepted']
        need(candidates==[p['version']],'adoption')
        row=record['episode']['index']+4
        W=trajectory[-1].readout.copy()
        W[row]=p['stored_row']
        need(sha(W[row].tobytes())==p['row_sha'],'F32 row')
        child=trajectory[-1].replace_readout(W)
        need(child.identity==p['version'] and child.core_id==parent.core_id,'model')
        trajectory.append(child)
    need(chain==evidence['evidence_chain'],'receipt chain')
    need(len(trajectory)==3,'versions')
    return tuple(trajectory)

if __name__=='__main__':
    if len(sys.argv) not in (2,3):raise SystemExit('python3 -IB inspect_rows.py SOURCE_TREE [LEASE_ROOT]')
    root=Path(sys.argv[1]).resolve()
    from lease_setup import CHECK,ROOT
    manifest=(root/'SHA256SUMS').read_bytes()
    need(sha(manifest)==CHECK,'manifest')
    for row in manifest.decode().splitlines():
        digest,k=row.split('  ')
        need(sha((root/k).read_bytes())==digest,'parent')
    sys.path.insert(0,str(root))
    from tools.hcsn.leased_stem_20261230.model import Stem
    p=Stem.loads((root/ROOT/'hepta_hcsn_leased_stem_v1.npz').read_bytes())
    models=reconstruct(p,sys.argv[2] if len(sys.argv)==3 else HERE.parent)
    print(json.dumps([m.identity for m in models]))

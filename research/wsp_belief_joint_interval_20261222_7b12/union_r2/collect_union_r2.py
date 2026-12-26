"""Collect existing development-only artifacts; no solver or model evaluation."""
from pathlib import Path
import gzip
import hashlib
import json
import tarfile
import io

ROOT=Path('/home/qian-qi/hepta-belief-joint-7b12-union-r2')

def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def write(path,raw):
    with path.open('xb') as f:f.write(raw)

def canonical(x):return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()

def main():
    for folder,target in [('run_002/attempts','run_002/ALL_BRANCH_ATTEMPTS.json.gz'),('numeric_diagnostic_001','numeric_diagnostic_001/ALL_BRANCH_ATTEMPTS.json.gz')]:
        attempts=[json.loads(p.read_text()) for p in sorted((ROOT/folder).glob('branch_*.json'))]
        expected=128 if folder.endswith('attempts') else 8
        assert len(attempts)==expected
        write(ROOT/target,gzip.compress(canonical(attempts),mtime=0))
    files=['UNION_R2_RESULT_ZH.md','EXECUTION_LINEAGE.json','run_union_r2_v2.py','r2_contract_v2.py',
           'qualify_contract_v3.py','union_review_f64_action_preimage.py','belief_intervals.py',
           'diagnose_numeric_branches.py','collect_union_r2.py','ARITHMETIC_QUALIFICATION_V3.json',
           'run_002/R2_PROTOCOL_BEFORE_SOLVER.json','run_002/SUMMARY.json','run_002/CANDIDATE_MANIFEST.json',
           'run_002/contract_rows.json.gz','run_002/candidates/candidate_000.f64le',
           'run_002/solver_outputs/branch_000.npz','run_002/ALL_BRANCH_ATTEMPTS.json.gz',
           'numeric_diagnostic_001/PROTOCOL_BEFORE_SOLVER.json','numeric_diagnostic_001/SUMMARY.json',
           'numeric_diagnostic_001/ALL_BRANCH_ATTEMPTS.json.gz']
    entries=[{'path':name,**pin((ROOT/name).read_bytes())} for name in files]
    manifest={'schema':'hepta.wsp.union-r2-delivery.v1','entries':entries,'file_count':len(entries),
              'payload_bytes':sum(x['bytes'] for x in entries),'no_model_or_solver_run':True,
              'sensitive_scope':'private research repository; parameter body equals already pinned parent; no credentials',
              'confirmation_records_read':0,'original_frozen_evidence_unchanged':True}
    write(ROOT/'PUBLICATION_ALLOWLIST.json',canonical(manifest))
    destination=ROOT/'union_r2_delivery.tar.gz'
    with tarfile.open(destination,'w:gz') as tar:
        for name in files+['PUBLICATION_ALLOWLIST.json']:
            raw=(ROOT/name).read_bytes(); info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o600;info.mtime=0
            tar.addfile(info,io.BytesIO(raw))
    receipt={'bundle':str(destination),**pin(destination.read_bytes()),'manifest':pin((ROOT/'PUBLICATION_ALLOWLIST.json').read_bytes()),'files':len(files)+1}
    write(ROOT/'COLLECTION_RECEIPT.json',canonical(receipt))
    print(json.dumps(receipt))

if __name__=='__main__':main()

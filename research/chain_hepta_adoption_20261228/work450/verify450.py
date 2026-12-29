"""Rebuild the public fixture offline. Check per-slot committed evidence and reported identities."""
from pathlib import Path
import sys,hashlib,json,subprocess,tempfile
D=Path(__file__).resolve().parent
A=D.parent/'work449'
def need(ok,label):
    if not ok:raise ValueError(label)
def read(f):return json.loads(f.read_bytes())
def one(args):
    return subprocess.run([sys.executable,'-ISBO',*map(str,args)],cwd=A,capture_output=True,check=True).stdout
obs=read(D/'observations.json')
need(obs['start']==obs['delivery'] and len(obs['delivery'])==6,'dispatch manifest')
with tempfile.TemporaryDirectory()as temp:
    folder=Path(temp)/'source'
    one(['fixture449.py',folder,'--projection','../work441/projection441.json'])
    pins={n:h for h,n in (s.split('  ') for s in (A/'TRANSFER.sha256').read_text().splitlines())}
    need(pins=={k:s for k,z,s in obs['delivery']},'six pins')
    for k,z,s in obs['delivery']:
        b=(A/k if k.endswith('.py') else folder/k).read_bytes()
        need((len(b),hashlib.sha256(b).hexdigest())==(z,s),k)
got=one(['check449.py',D])
need(got==(D/'observed450.json').read_bytes(),'receipts')
s=json.loads(got)
notes=read(D.parent/'work443/results443.json')
need(notes['declared_replica_target']==len(s['slots'])==3 and s['production_observation'] is False,'slots')
need([x['slot']for x in obs['operator_attested']]==[1,2,3] and all(x['install']==x['read']==0 for x in obs['operator_attested']),'operator note')
need(len({x['pointer_sha256']for x in s['slots']})==3,'independent slots')
expected=read(D.parent/'work441/projection441.json')['cells']
for k in ('model_root','environment_closure','wire_sha256','commitment_sha512'):
    need(expected[k]==s['version'][k],k)
need(s['install_stage_chunks']==s['install_source_chunks']==s['cold_read_chunks']==expected['chunk_scans']*3,'scans')
need(s['all_pass_payload_B']==3*s['physical_payload_B']==9*expected['payload_bytes'],'body')
print(json.dumps(dict(manifest_B=expected['wire_bytes'],per_slot_payload_B=expected['payload_bytes'],
      slots_read=3,individual_scans=s['cold_read_chunks'],bytes_each_scan=s['physical_payload_B'],
      all_three_passes_B=s['all_pass_payload_B'],live_logical_B=s['active_logical_B'],
      per_slot_pointer_B=s['active_logical_B']//3-expected['payload_bytes']-expected['wire_bytes'],
      installed_full_payload_equivalents=s['physical_payload_B']//expected['payload_bytes'],
      owner_contract_qualification=None,source='public synthetic TCV1',production_granted=False),sort_keys=True,indent=2))

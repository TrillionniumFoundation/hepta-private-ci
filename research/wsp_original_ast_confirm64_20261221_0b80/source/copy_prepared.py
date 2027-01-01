"""Relocate byte-identical prepared inputs, without old payload or science."""
from pathlib import Path
import hashlib,json,os
ROOT=Path('/tmp/wsp0b80-confirm64-original-ast-v2')
OLD=Path('/tmp/wsp0b80-confirm64-original-ast-v1')
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def read(name,identity=None):
 b=(OLD/name).read_bytes()
 if identity is not None:assert pin(b)==identity,name
 return b
def save(name,b):
 p=ROOT/name;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
def main():
 assert Path(__file__).resolve().parent==ROOT
 assert not any((OLD/n).exists() for n in ('actor','comparison','execution','EXECUTE_ONCE.lock'))
 raw=read('PROTOCOL.json',dict(bytes=6330,sha256='95097fcbb8754a66bb8bef1e05bf9a39152c125d1b61a74f8a3c816524837cc4'))
 protocol=json.loads(raw);mraw=read('INPUT_MANIFEST.json',protocol['input_manifest']);m=json.loads(mraw)
 wanted=dict(m['files'])
 for name in ('INPUT_MANIFEST.json','DECLARED_COMPARISON_INPUTS.json','EVALUATION_POLICY_BINDINGS.json',
  'PREPARATION_RECEIPT.json','provenance/CANDIDATE_OUTPUT_MANIFEST.json'):
  wanted[name]=protocol['auxiliary_files'][name]
 for name in ('provenance/old_construct.py','provenance/old_evaluate.py'):wanted[name]=protocol['sources'][name]
 copied={name:save(name,read(name,identity)) for name,identity in wanted.items()}
 copied['prior/V1_PROTOCOL.json']=save('prior/V1_PROTOCOL.json',raw)
 for name in ('rebuild_actor.py','compare_baselines.py'):
  copied['prior/'+name]=save('prior/'+name,read(name,protocol['sources'][name]))
 result=dict(schema='hepta.originalast64.copy-v1-inputs.v1',source_root=str(OLD),target_root=str(ROOT),
  source_protocol=pin(raw),copied_files=copied,old_v1_scientific_execution_observed=False,
  NumPy_imports=0,Actor=0,fit=0,DP=0,old_reference_payload_reads=0,
  scope='reuse byte-identical preexecution data and metadata; resource-only revision')
 b=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode()
 receipt=save('COPY_PREPARED_RECEIPT.json',b);print(json.dumps(dict(receipt=receipt,copied_files=len(copied),science=0)),flush=True)
if __name__=='__main__':main()

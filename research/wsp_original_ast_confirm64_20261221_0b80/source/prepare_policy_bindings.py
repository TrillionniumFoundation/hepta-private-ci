"""Pin original evaluator parent-action artifacts without reading their payloads."""
from pathlib import Path
import ast,hashlib,json,os
ROOT=Path('/tmp/wsp0b80-confirm64-original-ast-v2');OLD=Path('/tmp/wsp0b80-six-arm-confirm64-rog-v1')
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def save(name,b):
 f=ROOT/name;f.parent.mkdir(parents=True,exist_ok=True)
 with f.open('xb') as out:out.write(b);out.flush();os.fsync(out.fileno())
 return pin(b)
def main():
 assert Path(__file__).resolve().parent==ROOT and not (ROOT/'actor').exists()
 raw=(OLD/'candidate/OUTPUT_MANIFEST.json').read_bytes()
 assert pin(raw)==dict(bytes=104992,sha256='7ef4c6baf392f6649f08309253485704cc2068f3b2a258113599ef0a2629cd13')
 rawpin=save('provenance/CANDIDATE_OUTPUT_MANIFEST.json',raw)
 om={x['name']:{k:x[k] for k in ('bytes','sha256')} for x in json.loads(raw)}
 cm=json.loads((ROOT/'provenance/CANDIDATE_INPUT_MANIFEST.json').read_bytes())
 em=json.loads((ROOT/'provenance/EVALUATION_INPUT_MANIFEST.json').read_bytes())
 assert all(c['legacy_reuse']==c['action_reuse']=={} for c in em['cases'])
 files={};cases={};source={}
 for c in cm['cases']:
  name=c['output_name'];cases[name]={}
  for a in ('e6','r3'):
   relative=name+'/'+a+'_ACTIONS.u8';identity=om[relative]
   assert identity==cm['inputs'][c['actions'][a]]
   target=str(OLD/'candidate'/relative);files[target]=identity;cases[name][a]=target
 for name in ('construct.py','evaluate.py'):
  b=(OLD/name).read_bytes();assert pin(b)==cm['inputs'][name];compile(ast.parse(b),name,'exec')
  source['provenance/old_'+name]=save('provenance/old_'+name,b)
 record=dict(schema='hepta.originalast64.old-evaluation-policy-binding.v1',manifest=rawpin,files=files,cases=cases,
  source=source,policy_hash_equalities=128,old_evaluator_legacy_action_reuse_empty=True,
  payload_reads=0,Actor=0,teacher=0,fit=0,DP=0)
 b=(json.dumps(record,sort_keys=True,separators=(',',':'))+'\n').encode()
 result=save('EVALUATION_POLICY_BINDINGS.json',b)
 print(json.dumps(dict(binding=result,policy_hash_equalities=128,payload_reads=0,source=source)),flush=True)
if __name__=='__main__':main()

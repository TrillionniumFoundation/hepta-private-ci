"""Prepare first-case inputs and source pins only; no NumPy/model execution."""
from pathlib import Path
import ast,hashlib,json,os,sys
ROOT=Path(__file__).resolve().parent
FAILED=Path('/tmp/wsp0b80-ownc-head196-rog-v1')
EPOCH=Path('/tmp/wsp0b80-epoch241-rog-v1')
ORIGINAL=EPOCH/'original_source/selected/event/inputs/original_sources'
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def need(x,m):
 if not x:raise RuntimeError(m)
def read(p,expected=None):
 b=Path(p).read_bytes()
 if expected is not None:need(pin(b)==expected,'exact source/input '+str(p))
 return b
def save(name,b):
 p=ROOT/name;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
def main():
 need(str(ROOT)=='/tmp/wsp0b80-ownc-head196-producer-diagnostic-v1','fixed isolated root')
 need(not (ROOT/'actual').exists(),'no diagnostic execution before preparation')
 mr=read(FAILED/'INPUT_MANIFEST.json',dict(bytes=587290,sha256='e77f4ae103682606665ac039a5041393ead4ab30589de924bc9223d0af577a36'))
 m=json.loads(mr);c=m['cases'][0]
 need(c['case_id']=='old33_00_old_00' and c['output_name']=='development_000' and c['states']==368,'fixed first failed case')
 oldmr=read(EPOCH/'output/OUTPUT_MANIFEST.json',dict(bytes=790154,sha256='fa7bf574516727749a6139996ed1bd7e5e8228ad4420ab5cb96a3914feb9e3f8'))
 om={v['name']:{k:v[k] for k in ('bytes','sha256')} for v in json.loads(oldmr)}
 inputs={};provenance={}
 def cp(src,name,identity=None):
  b=read(src,identity);inputs[name]=save(name,b);provenance[name]=str(src)
 cp(FAILED/'inputs/e6.json.gz','inputs/e6.json.gz',m['inputs']['inputs/e6.json.gz'])
 cp(FAILED/c['world'],'inputs/WORLD.json.gz',m['inputs'][c['world']])
 cp(FAILED/c['forward50'],'inputs/E6_FORWARD50.f64le.gz',m['inputs'][c['forward50']])
 need(inputs['inputs/E6_FORWARD50.f64le.gz']==om['development_000/e6_FORWARD50.f64le.gz'],'cache transfer identity')
 for old,new in (('development_000/E6_X85.f64le.gz','inputs/E6_X85.f64le.gz'),('development_000/e6_ACTIONS.u8','inputs/E6_ACTIONS.u8')):
  cp(EPOCH/'output'/old,new,om[old])
 cp(EPOCH/'NUMERIC_PROFILE.json','inputs/ORIGINAL_NUMERIC_PROFILE.json',dict(bytes=1547,sha256='184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8'))
 for name in ('joint_deploy.py','joint_task.py','legacy_task.py','checked_replay.py'):
  cp(ORIGINAL/name,'pinned/'+name,m['inputs']['pinned/'+name])
 cp(FAILED/'event_io.py','event_io.py',dict(bytes=2146,sha256='c7fd188c0a0edd5a860d3a82b6909e92d4bf9e2bc16e14ab528c150af23b00b0'))
 cp(FAILED/'io_contract.py','io_contract.py',dict(bytes=1390,sha256='2a2c928fe86f050b91afc34974088b6a564f09f00cde69339cdadd65e8a2044e'))
 for src,name,identity in (
  (FAILED/'PROTOCOL.json','provenance/FAILED_STUDY_PROTOCOL.json',dict(bytes=9391,sha256='17dea2a6e37279effef4ca690f742abf4970017b7966bb3711d1f96f715f5dad')),
  (FAILED/'fit/RESULT.json','provenance/FAILED_FIT_RESULT.json',dict(bytes=1247,sha256='70dbe80b8e1de11d1413cdbb1480cdf36f5a5f9a358aab02d9fc4015df720761')),
  (EPOCH/'run.py','provenance/epoch241_run.py',dict(bytes=19708,sha256='595a60c202e3c948627e3b9bb93992ebb311560618b04e8ee214a8fab4e6be5b')),
  (EPOCH/'original_source/source/fresh_interfaces.py','provenance/fresh_interfaces.py',dict(bytes=8569,sha256='0929b489f76f7673cc2990d58b91a4ca57082a13dbc46e44636fb390cb7a91c1')),
  (EPOCH/'original_source/selected/event/inputs/vendor/original.py','provenance/vendor_original.py',dict(bytes=5488,sha256='76932656db062610375356037a9dd131390ea1ec2ee8ab4022bc89e324eecc76'))):cp(src,name,identity)
 selected={name:om[name] for name in ('development_000/E6_X85.f64le.gz','development_000/e6_FORWARD50.f64le.gz','development_000/e6_ACTIONS.u8')}
 save('INPUT_MANIFEST.json',jb(dict(schema='hepta.firstcase-producer-diagnostic.inputs.v1',inputs=inputs,original_paths=provenance,
  case={k:c[k] for k in ('case_id','output_name','group','split','states','ordinal')},
  original_output_manifest=pin(oldmr),original_output_selected=selected,source_study_manifest=pin(mr),
  copied_payloads_allowed_only=True,independent_law_or_teacher_payloads_copied=False)))
 for path in ROOT.rglob('*.py'):compile(ast.parse(path.read_bytes(),filename=str(path)),str(path),'exec')
 receipt=dict(inputs=len(inputs),copied_bytes=sum(x['bytes'] for x in inputs.values()),source_input_manifest=pin(mr),
  diagnostic_input_manifest=pin(read(ROOT/'INPUT_MANIFEST.json')),NumPy_imports=0,Actor=0,hidden=0,fit=0,teacher=0,DP=0)
 save('PREPARATION_RECEIPT.json',jb(receipt));print(json.dumps(receipt),flush=True)
if __name__=='__main__':main()

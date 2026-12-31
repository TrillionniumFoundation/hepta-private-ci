"""Frozen compact scoring payloads through the existing owned HIA kernel."""
import argparse
from datetime import datetime,timezone
import hashlib,json,struct,subprocess
from pathlib import Path
import shutil
from tools.hcsn.ndu_alpha_native_20261231 import raw
from . import reduce
PIN='4959d90065628ef211531e7272e74d4f980d11b3'
IMAGE='e9901eee2776c287bfa5bce9af2850eb6bebff63a4c763bee3ce06810b33147b'
def sha(x):return hashlib.sha256(x).hexdigest()
def save(path,x):
 with path.open('x') as f:json.dump(x,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
def run(arithmetic,hepta,out):
 assert subprocess.check_output(['git','-C',str(hepta),'rev-parse','HEAD'],text=True).strip()==PIN
 result=json.loads((arithmetic/'RESULT.json').read_text());assert result['status']=='passed'
 protocol=json.loads((arithmetic/'PROTOCOL.json').read_text())
 assert sha(Path(reduce.__file__).read_bytes())==protocol['sources']['reduce.py']
 decisions=json.loads((arithmetic/'DECISIONS_DERIVED.json').read_text())
 payloads={h:bytes.fromhex(v) for h,v in json.loads((arithmetic/'ALPHA_PAYLOADS.json').read_text()).items()}
 files={sha(p.read_bytes()):p.name for p in arithmetic.glob('*.npz')}
 cases=[]
 for entry in decisions:
  d=entry['decision'];name=files[d['head_archive']];stem=name.replace('.npz','')+'_'+d['table']
  plan=json.loads((arithmetic/(stem+'.plan.json')).read_text());c=(arithmetic/(stem+'.nac')).read_bytes()
  assert c==reduce.config(plan,int(d['table'].startswith('ordinary')))
  old=payloads[d['alpha_output_sha256']];dimension,n,cursor=struct.unpack_from('<III',old,4)
  q=struct.unpack_from('<'+'I'*dimension,old,16);scores=struct.unpack_from('<'+'Q'*n,old,16+4*dimension)
  keep=plan['kept_original_rows'];small=[scores[i] for i in keep];best=max(range(len(small)),key=lambda i:small[i])
  assert keep[best]==d['selected_row']
  s=b'NAS1'+struct.pack('<III',dimension,len(keep),cursor)+struct.pack('<'+'I'*dimension,*q)+bytes([0xa5])*(8*len(keep)+4)
  expected=s[:16+4*dimension]+struct.pack('<'+'Q'*len(small),*small)+struct.pack('<I',best)
  cases.append(dict(name=entry['name'],head_archive=d['head_archive'],table=d['table'],original_selected=d['selected_row'],kept_original_rows=keep,
   config_hex=c.hex(),input_hex=s.hex(),expected_hex=expected.hex(),previous_full_output_sha256=sha(old)))
 assert len(cases)==18
 out.mkdir(exist_ok=False);save(out/'CASES.json',cases)
 source=Path(__file__).read_bytes();(out/'qualify_native.py').write_bytes(source)
 dependencies={}
 root=Path(__file__).resolve().parents[2]
 for name in ['tools/hcsn/ndu_alpha_native_20261231/raw.py','tools/hcsn/numeric_belief_native_20261231/native_f32_patch_adapter.py','tools/hcsn/numeric_belief_native_20261231/hia_loader.py']:
  data=(root/name).read_bytes();dependencies[name]=sha(data);target=out/'source'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
 assert subprocess.run(['git','-C',str(hepta),'diff','--exit-code'],capture_output=True).returncode==0
 save(out/'PROTOCOL.json',dict(dependencies=dependencies,schema='hepta.ndu-compact-native-frozen.v1',frozen_utc=datetime.now(timezone.utc).isoformat(),hepta_commit=PIN,
  qualifier_sha256=sha(source),arithmetic_result_sha256=sha((arithmetic/'RESULT.json').read_bytes()),cases_sha256=sha((out/'CASES.json').read_bytes()),
  expected_image_sha256=IMAGE,planned_owned_queries=18,planned_build_admission_cases=3,build_baseline_and_candidate_counted_separately=True,
  scientific_samples=0,model_state_updates=0,weight_edits=0))
 save(out/'START.json',dict(started_utc=datetime.now(timezone.utc).isoformat(),protocol_sha256=sha((out/'PROTOCOL.json').read_bytes())))
 checks=[];blob={};native=None
 try:
  native=raw.NativeAlpha(hepta,out/'native_alpha')
  assert native.receipt['native_image']['sha256']==IMAGE
  with (out/'RESULTS.jsonl').open('x') as log:
   for i,case in enumerate(cases):
    c=bytes.fromhex(case['config_hex']);s=bytes.fromhex(case['input_hex']);expected=bytes.fromhex(case['expected_hex'])
    code,after,receipt=native.query(c,s,request_key='compact-row-fixed-case/'+str(i))
    row=dict(name=case['name'],status=code,output_sha256=sha(after),expected_sha256=sha(expected),all_bytes_equal=after==expected,receipt=receipt)
    log.write(json.dumps(row,sort_keys=True)+'\n');log.flush()
    for data in (c,s,after):blob[sha(data)]=data.hex()
    checks.append(row);assert code==0 and after==expected
 finally:
  save(out/'PARTIAL_PAYLOADS.json',blob)
  if native is not None:
   save(out/'PARTIAL_OWNED_CALLS.json',native.calls)
   native.close()
 save(out/'PAYLOADS.json',blob);save(out/'OWNED_CALLS.json',native.calls)
 measurements=json.loads((out/'native_alpha/measurements.json').read_text());reports=[]
 def reports_in(value,path):
  if isinstance(value,dict):
   if 'measured_calls' in value:reports.append(dict(path=path,measured_calls=value['measured_calls'],completed_cases=value.get('completed_cases'),complete=value.get('complete')))
   for k,v in value.items():reports_in(v,path+'/'+k)
  elif isinstance(value,list):
   for i,v in enumerate(value):reports_in(v,path+'/'+str(i))
 reports_in(measurements['native_runs'],'native_runs')
 assert len(native.calls)==len(checks)==18 and all(r['complete'] for r in reports)
 admission=sum(r['measured_calls'] for r in reports);assert admission==6
 closed=json.loads((out/'native_alpha/closed.json').read_text());assert closed['closed'] and not closed['active'] and not closed['blocked']
 final=dict(schema='hepta.ndu-compact-native-result.v1',status='passed',owned_compact_scoring_calls=18,build_admission_native_calls=admission,total_new_native_calls=18+admission,admission_reports=reports,original_complete_head_archives_unchanged=True,retained_full_baselines_reexecuted=0,new_model_state_updates=0,new_scientific_samples=0,weight_edits=0,all_18_outputs_equal_pre_frozen_expected_bytes=True,native_image=native.receipt['native_image'],closed=True,scope='owned HIA compact score buffer execution; not live typed Cell binding or full episode adoption',protocol_sha256=sha((out/'PROTOCOL.json').read_bytes()))
 save(out/'RESULT.json',final);print(json.dumps(final,indent=2,sort_keys=True))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--arithmetic',type=Path,required=True);p.add_argument('--hepta',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.arithmetic,a.hepta,a.output)

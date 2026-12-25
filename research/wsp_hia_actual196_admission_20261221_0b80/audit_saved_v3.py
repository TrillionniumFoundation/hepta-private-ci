"""Audit retained admission and original Head196 words; no model or native execution."""
from pathlib import Path
import json,hashlib,struct,time,resource
ROOT=Path(__file__).resolve().parent
RET=ROOT/'retained'
FIT=Path('/home/qian-qi/wsp0b80-ownc-head196-continuation-v3/fit')
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_bytes())
def ref(r,p):assert r['sha256']==sha(p.read_bytes()),str(p)
def header(b):
 end=8+int.from_bytes(b[:8],'little')
 return end,json.loads(b[8:end])
def main():
 wall,cpu=time.monotonic(),time.process_time()
 protocol=read(ROOT/'PROTOCOL_FROZEN.json')
 assert sha((ROOT/'PROTOCOL_FROZEN.json').read_bytes())=='70838f05da7202437bcc71b109274a6d92abe449226f61a9dd1a004ab580f373'
 recovered=[]
 for i in range(6):
  manifest=read(ROOT/('RECOVERY_BATCH_'+str(i)+'.json'))
  assert manifest['recovery_only'] and manifest['new_model_calls']==manifest['new_native_calls']==0
  for row in manifest['rows']:
   b=(ROOT/row['file']).read_bytes()
   assert len(b)==row['bytes'] and sha(b)==row['sha256']
   recovered.append(row)
 assert len(recovered)==41
 for n,pin in protocol['source_and_inputs'].items():
  if n=='AXIS_BINDING.json':continue
  b=(ROOT/n).read_bytes();assert len(b)==pin['bytes'] and sha(b)==pin['sha256'],n
 p=(FIT/'PARENT_HEAD196.safetensors').read_bytes()
 j=(FIT/'direct_joint196/HEAD196.safetensors').read_bytes()
 assert sha(p)=='05ba53e319dc0bec062edb0dd69738d6717a3ff67f7a13823635428c14cb222b'
 assert sha(j)=='c1a287f663206dd3a59cafaef04d9b9b9347946e72d238542bdd3795087a4f4c'
 pe,ph=header(p);je,jh=header(j)
 assert len(p)==len(j)==1968 and pe==je==400
 t0=(FIT/'THETA0.f64le').read_bytes();t1=(FIT/'direct_joint196/THETA.f64le').read_bytes()
 assert sha(t0)=='97999769775dcd1eb7c37e498500bcaf377a12d472343be36c718dc8124060c8'
 assert sha(t1)=='b242da13ff2d90384bd3ac209a309dcefe7ae5190c341f6141730a7986f4b075'
 words=[];extents=[];rows=[]
 for name in ('network.w2','network.b2'):
  assert ph[name]==jh[name] and ph[name]['dtype']=='F64'
  lo,hi=ph[name]['data_offsets']
  for k in range((hi-lo)//8):
   ti=(k//48)*49+k%48 if name=='network.w2' else k*49+48
   before=p[pe+lo+k*8:pe+lo+k*8+8];after=j[je+lo+k*8:je+lo+k*8+8]
   assert before==t0[8*ti:8*ti+8] and after==t1[8*ti:8*ti+8]
   a,b=struct.unpack('<II',before);c,d=struct.unpack('<II',after)
   assert b&0x7ff00000!=0x7ff00000 and d&0x7ff00000!=0x7ff00000
   words.append([a,b,a,b,c,d]);extents.append([2040,472,472+lo,hi-lo,k,0])
   rows.append(dict(tensor=name,index=k,theta49_index=ti,absolute_offset=472+lo+k*8))
 assert len(rows)==196 and {x['theta49_index'] for x in rows}==set(range(196))
 axis=dict(patch_plan_sha256='23547a31ab278c911580357ad5dd299ed6e7eafc042ff937fcc2f6ffeb9352c0',rows=rows)
 raw=(json.dumps(axis,indent=2)+'\n').encode()
 exact_axis=sha(raw)==protocol['source_and_inputs']['AXIS_BINDING.json']['sha256']
 if exact_axis:
  if (ROOT/'AXIS_BINDING.json').exists():assert (ROOT/'AXIS_BINDING.json').read_bytes()==raw
  else:
   with (ROOT/'AXIS_BINDING.json').open('xb') as f:f.write(raw)
 summaries=[]
 for stem,args in [('word',words),('extent',extents)]:
  load=lambda name:read(RET/(stem+'.'+name+'.json'))
  w=read(ROOT/(stem+'.workload.json'))
  assert [x['arguments'] for x in w['cases']]==args
  assert w['warmup_iterations']==0 and w['repetitions']==1
  assert all(x['expected']==dict(status='returned',values=[0]) for x in w['cases'])
  r=load('evaluation_receipt');m=load('measurements');build=load('build_receipt')
  core=load('core_verification');verify=load('native_verification');proof=load('refinement_evidence')
  cost=load('full_cost_ledger');context=load('context_manifest')
  for kind in ('build_receipt','measurements','full_cost_ledger'):ref(r[kind],RET/(stem+'.'+kind+'.json'))
  assert r['report_complete'] and r['termination_confirmed'] and r['planned_workload_complete']
  assert not r['adopted'] and not r['net_optimization_benefit_proved']
  assert r['outcome']==m['outcome']=='unchanged' and m['improvement_ratio']==0
  assert r['context']==m['context']==core['context']==verify['context']==cost['context']
  ref(r['context'],RET/(stem+'.context_manifest.json'))
  assert r['baseline_artifact']==r['candidate_artifact']==m['baseline_artifact']==m['candidate_artifact']
  ref(r['candidate_artifact'],RET/(stem+'.native_artifact.elf'))
  cp=RET/(stem+'.candidate_core.json')
  assert sha(cp.read_bytes())==r['candidate_core_sha256']==r['baseline_core_sha256']
  assert read(cp)==read(ROOT/(stem+'.core.json'))
  assert context['workload']==m['workload'];ref(context['workload'],ROOT/(stem+'.workload.json'))
  assert context['catalog_sha256']==r['installation']['catalog_sha256']
  assert m['planned_cases']==196 and m['planned_workload_complete'] and len(m['observations'])==196
  for i,o in enumerate(m['observations']):
   assert o['index']==i and o['arguments']==args[i]
   for name in ('baseline_native','candidate_native','baseline_vm','candidate_vm'):
    assert o[name]['status']=='returned' and o[name]['values']==[0] and not o[name].get('mismatch',False)
  for label in ('baseline','candidate'):
   n=m['native_runs'][label]['normal']['report'];v=m['reference_runs'][label]['report']
   assert m['native_runs'][label]['traps']==[]
   assert n['complete'] and n['completed_cases']==n['measured_calls']==196
   assert v['complete'] and v['completed_cases']==196 and v['native_code_executed'] is False
  assert all(c['status']=='proved' for c in core['checks']+verify['checks'])
  assert {c['claim'] for c in verify['checks']}=={'encoding_check','lowering_refinement'}
  assert proof['outcome']=='proved' and proof['deadline_met']
  val=proof['validation'];assert val['ok'] and val['complete'] and val['checker']['producer_reemission_used'] is False
  assert val['subject']['core_sha256']==r['candidate_core_sha256']
  assert val['subject']['final_image_sha256']==r['candidate_artifact']['sha256']
  assert val['subject']['foreign_buffer_exports']==[]
  ref(build['object_artifact'],RET/(stem+'.object.o'))
  assert val['subject']['object_sha256']==build['object_artifact']['sha256']
  assert [x['result'] for x in val['obligations']]==['sat']+['unsat']*4
  for q,o in zip(proof['queries'],val['obligations']):
   assert q['name']==o['query_file'] and q['sha256']==o['query_sha256']
   ref(q['artifact'],RET/(stem+'.'+q['name']))
  assert cost['future_execution_count']=='0' and not cost['full_search_cost_complete']
  summaries.append(dict(primitive=stem,cases=196,native_calls=392,vm_calls=392,
   source_operations=sum(len(b['ops']) for f in read(cp)['functions'] for b in f['blocks']),
   native_sha256=r['candidate_artifact']['sha256'],core_sha256=r['candidate_core_sha256'],
   model_counts=val['model_counts'],limits=val['limits'],proof_seconds=val['elapsed_seconds'],
   proof_scope=proof['proof_binding']['domain'],
   context_tool_seconds_before_evaluation=int(cost['context_tool_wall_ns_before_evaluation'])/1e9,
   evaluation_seconds_through_report=int(cost['evaluation_wall_ns_through_report'])/1e9,
   native_child_seconds_included=int(cost['native_child_wall_ns'])/1e9,
   global_unattributed_discovery_seconds_not_allocated=int(cost['unattributed_discovery_artifact_read_wall_ns'])/1e9,
   full_search_cost_complete=False,adopted=False))
 result=dict(schema='hepta.wsp.head196.hia-admission.recovered-audit.v1',complete=True,
  prior_audit_failure='v1 job1a29afef1ad-d253-6900 expected empty dict for traps; actual frozen schema has empty list; v2 job1a29b0384ec-d253-693b expected integer0 for future execution count but actual schema has decimal string0; no HIA/model reexecution',
  recovered_files_verified=recovered,primitives=summaries,actual_original_196_parameter_words_matched=True,
  original_axis_binding_byte_recovered=exact_axis,original_derived_full_header_not_recovered_in_this_audit=True,
  extent_scope='2040-byte derived view/header end472 declared by frozen workload; original F64 tensor extents and parameter words checked; old derived header bytes not recovered here',
  new_native_calls=0,new_model_calls=0,new_fit_steps=0,original_native_calls=784,original_vm_calls=784,
  native_transaction_executed=False,whole_runtime_hia_proved=False,quality_gain_proved=False,
  audit_cpu_seconds_before_write=time.process_time()-cpu,audit_wall_seconds_before_write=time.monotonic()-wall,
  audit_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 with (ROOT/'SAVED_AUDIT_RESULT_V3.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
 print(json.dumps({k:v for k,v in result.items() if k not in ('recovered_files_verified','primitives')}),flush=True)
if __name__=='__main__':main()

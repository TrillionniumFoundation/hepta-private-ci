"""One original-AST E6/R3 replay of the already frozen confirmation64."""
from pathlib import Path
import gzip,json,os,signal,struct,sys,time,traceback
import allowed_actor
from numeric_profile import profile,THREADS
from qualification_common import contract,budget,first_legal,stage_resources,manifest_identity
from io_contract import install_scope
from bounded_io import Writer
from event_io import need,pin,read,json_read

ARMS=('e6','r3')
def main(root,protocol_sha):
 entered=time.monotonic();root,p,m=contract(root,protocol_sha);_,check=budget('actor',p)
 out=Writer(root/'actor',cap=100663296);rows=[];events=[];opened=set();active=None;active_index=None;buffers=None;actions=None;x85=None
 counts=dict(Actor_calls_started=0,Actor_calls_completed=0,extra_public_feature_rows=0,
  completed_by_model={a:0 for a in ARMS},worlds_completed=0,teacher=0,fit=0,DP=0,new_worlds=0)
 result=dict(schema='hepta.originalast64.actor-result.v1',completed=False,counts=counts,
  source_protocol_sha256=protocol_sha,source_AST_transformed=False,old_reference_payloads_read=0,production_NDU_qualified=False)
 try:
  need(all(os.environ.get(k)=='1' for k in THREADS),'thread environment fixed before NumPy import')
  import numpy as np
  expected=json_read(root/'allowed/ORIGINAL_NUMERIC_PROFILE.json',m['files']['allowed/ORIGINAL_NUMERIC_PROFILE.json'])
  before=profile(np);need(before==expected,'exact original recorded NumPy/BLAS profile');out.json('PROFILE_BEFORE.json',before)
  out.json('EXTRA_CURRENT_NUMERIC_OBSERVATIONS.json',dict(numpy_cpu_features=np._core._multiarray_umath.__cpu_features__,
   NPY_DISABLE_CPU_FEATURES=os.environ.get('NPY_DISABLE_CPU_FEATURES'),numpy_error_policy=np.geterr(),
   scope='current observations; full original dispatch/FPE fields were not recorded'))
  permitted=[root/name for name in p['sources']]+[root/'PROTOCOL.json',root/'INPUT_MANIFEST.json']
  permitted += [root/name for name in m['files'] if name.startswith('allowed/')]
  permitted += [Path('/proc/self/maps'),Path('/usr/bin/python3.14'),Path(np._core._multiarray_umath.__file__).resolve()]
  permitted += list(expected['loaded_libraries'])
  events,opened=install_scope(permitted,out.root,m['dependency_roots'])
  interfaces=allowed_actor.load(root/'pinned',np);out.json('SOURCE_AST_IDENTITY.json',interfaces.identity)
  actors={a:interfaces.Actor(json_read(root/('allowed/'+a+'.json.gz'),m['files']['allowed/'+a+'.json.gz'])) for a in ARMS}
  for case in m['cases']:
   check();active=case;active_index=None;name=case['output_name'];world=json_read(root/case['world'],m['files'][case['world']]);n=case['states']
   need(set(world)=={'public','states','masks','root'} and world['root']==0,'allowed world fields only')
   need(len(world['states'])==len(world['masks'])==n,'complete saved state graph')
   buffers={a:bytearray() for a in ARMS};actions={a:bytearray() for a in ARMS};x85=bytearray()
   for i,(state,mask) in enumerate(zip(world['states'],world['masks'])):
    check();active_index=i
    for a in ARMS:
     counts['Actor_calls_started']+=1;need(counts['Actor_calls_started']<=57622,'fixed call ceiling')
     pred=actors[a].predict(world['public'],state);counts['Actor_calls_completed']+=1;counts['completed_by_model'][a]+=1
     row=pred['q']+[pred['belief'],pred['logit']]+pred['mass']+pred['bank']
     need(len(row)==50 and len(pred['q'])==6 and len(pred['mass'])==33 and len(pred['bank'])==9,'forward50 axes')
     need(np.isfinite(row).all(),'finite full original forward')
     buffers[a].extend(struct.pack('<50d',*row));actions[a].append(first_legal(pred['q'],mask))
     if a=='e6':
      pub=interfaces.public(world['public'],state);counts['extra_public_feature_rows']+=1
      need(pub.shape==(43,) and np.isfinite(pub).all(),'original public43')
      x=np.r_[pub,pred['mass'],pred['bank']].astype('<f8');need(x.shape==(85,),'saved X85')
      x85.extend(x.tobytes())
   need(all(len(buffers[a])==n*400 and len(actions[a])==n for a in ARMS) and len(x85)==n*680,'all state words saved')
   row={k:case[k] for k in ('case_id','output_name','ordinal','group','split','states')};row.update(world=case['world'],forward={},actions={})
   for a in ARMS:
    for field,suffix,b in (('forward','_FORWARD50.f64le.gz',gzip.compress(bytes(buffers[a]),mtime=0)),('actions','_ACTIONS.u8',bytes(actions[a]))):
     record=out.save(name+'/'+a+suffix,b);row[field][a]=record
   row['E6_X85']=out.save(name+'/E6_X85.f64le.gz',gzip.compress(bytes(x85),mtime=0))
   rows.append(row);counts['worlds_completed']+=1;active=None;buffers=None;actions=None;x85=None
   if len(rows)%16==0:print(json.dumps(dict(phase='original-Actor',worlds=len(rows),Actor_calls=counts['Actor_calls_completed'])),flush=True)
  need(counts['Actor_calls_started']==counts['Actor_calls_completed']==57622,'exactly57622 full original calls')
  need(counts['completed_by_model']=={a:28811 for a in ARMS} and counts['extra_public_feature_rows']==28811,'both full parents and E6 feature rows')
  need(counts['worlds_completed']==64,'all64 before comparison')
  after=profile(np);need(after==expected,'same recorded profile after all original Actors');out.json('PROFILE_AFTER.json',after)
  for name,identity in p['sources'].items():read(root/name,identity)
  for name,identity in m['files'].items():
   if name.startswith('allowed/'):read(root/name,identity)
  record=out.json('ALL_ACTOR_OUTPUTS.json',dict(cases=rows,model_sha256=m['model_sha256'],worlds=64,states=28811,
   original_AST=True,full_Actor_calls=57622,source_protocol_sha256=protocol_sha))
  result.update(completed=True,all_actor_outputs=record,profile_sha256=pin(read(out.root/'PROFILE_AFTER.json'))['sha256'],
   recorded_profile_equal=True,full_kernel_equivalence_proven=False,
   scope='fixed64 original AST qualification; old unrecorded dispatch/FPE fields remain unknown')
 except BaseException as exc:
  result['error']=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc(),
   active_case=None if active is None else active['output_name'],active_row=active_index)
  if active is not None and buffers is not None:
   prefix=active['output_name']+'/PARTIAL_'
   for a in ARMS:
    out.save(prefix+a+'_FORWARD50.f64le.gz',gzip.compress(bytes(buffers[a]),mtime=0))
    out.save(prefix+a+'_ACTIONS.u8',bytes(actions[a]))
   out.save(prefix+'E6_X85.f64le.gz',gzip.compress(bytes(x85),mtime=0))
 resources=stage_resources(entered);result['resources_before_final_writes']=resources
 if resources['CPU_seconds_including_interpreter_start']>240 or resources['wall_seconds']>430:
  result['completed']=False;result['resource_failure']=True
 out.json('PYTHON_OPEN_AUDIT.json.gz',dict(events=events.copy(),reads=sorted(opened),scope='before final metadata; Python audit, not OS sandbox'))
 out.json('RESULT.json',result);out.finish()
 final=stage_resources(entered);qualified=final['CPU_seconds_including_interpreter_start']<=240 and final['wall_seconds']<=430
 if result['completed'] and qualified:
  out.json('SEALED_ORIGINAL_ACTORS.json',dict(schema='hepta.originalast64.actor-seal.v1',
   source_protocol_sha256=protocol_sha,manifest=manifest_identity(out),all_actor_outputs=result['all_actor_outputs'],
   counts=counts,profile_sha256=result['profile_sha256'],resources_after_manifest=final,
   old_reference_payloads_read=0,complete_before_old_reference_payload_reads=True))
 signal.alarm(0)
 print(json.dumps(dict(completed=result['completed'],resource_qualified=qualified,counts=counts,resources=final,error=result.get('error'))),flush=True)
 return 0 if result['completed'] and qualified else 1

if __name__=='__main__':
 need(len(sys.argv)==3,'ROOT PROTOCOL_SHA required');raise SystemExit(main(sys.argv[1],sys.argv[2]))

"""One explicit post-G/R target transport gate or exact original-byte assembly."""
from pathlib import Path
import argparse,base64,json,sys,os,time,traceback
ROOT=Path('/home/qian-qi/work/ndu-n7-target-operator-93254713-v1')
SOURCE=ROOT/'source'
NEW=Path('/home/qian-qi/work/ndu-modal4-prospective-new-candidates-93254713-v1')
NEW_SHA='1c91743e3f48fd4961534c294fa283623c66abc8e0aa4207be7b9c050af0dcf0'
sys.path.insert(0,str(NEW/'source'))
from new7_common import *
from new7_artifacts import admit
from pp_io import save as bound_save,write as bound_write,normal
from actor72_io import manifest as limited_manifest
OPERATOR_ROOT=Path('/home/qian-qi/work/ndu-n7-target-operator-93254713-v1')
OPERATOR_SOURCE=OPERATOR_ROOT/'source'
KEYS={'gate':'ndu-new7-before-target-release-gate-93254713-v1',
      'assemble':'ndu-original-n7-target-transport-assembly-93254713-v1'}
def operator_state(sha):
 return limited_manifest(OPERATOR_SOURCE,'SOURCE_MANIFEST.json',sha)
def checked_plan():
 p=parse(read(OPERATOR_SOURCE/'RELEASE_PLAN.json',1<<20))
 if p['schema']!='ndu.n7.exact-target-operator-plan.v1':
  raise ValueError('Exact frozen release plan')
 if (p['new_generation_source_manifest_sha256']!=NEW_SHA or p['source_host']!='desktop'
     or p['destination_host']!='rog' or p['source_calls_expected']!=35
     or p['target_decode_score_encoder_model_calls']!=0 or p['global_never_exposed_claim'] is not False):
  raise ValueError('Disclosed finite original-byte operator scope')
 return p
def admit_barriers(plan):
 reg=registration();state=source_state(NEW_SHA)
 freeze,public,gp,rp=context(reg)
 saved=parse(external(plan['new_G_R_complete'],1<<20))
 if (saved['passed'] is not True or saved['schema']!='ndu.new7.actual-G-R-complete-before-T.v1'
     or saved['source_manifest_sha256']!=NEW_SHA or saved['registration_identity']!=digest(reg)
     or saved['R_payloads_read_in_full']!=1120 or saved['T_access_permitted'] is not False):
  raise ValueError('Full registered prospective generation and independent readback')
 gb=parse(external(saved['generation_binding'],1<<20))
 rb=parse(external(saved['independent_readback_binding'],1<<20))
 gen,gproof=admit(gb,'G',NEW_SHA,reg);rr,rproof=admit(rb,'R',NEW_SHA,reg)
 if (parse(read(Path(rb['root'])/'control/INPUT_BINDING.original.json',1<<20))['generation']!=gb
     or rr['generation_closure_identity']!=gen['closure_identity']
     or rr['payloads_read_in_full']!=1120 or rr['new_model_codec_native_target_calls']!=0):
  raise ValueError('Independent actual R of precisely this G')
 sf=plan['scoring_source'];sm=external(sf['manifest'],1<<20)
 if Path(sf['manifest']['path'])!=Path(sf['root'])/'SOURCE_MANIFEST.json':
  raise ValueError('Exact scoring source root')
 scoring=limited_manifest(Path(sf['root']),'SOURCE_MANIFEST.json',sf['manifest']['sha256'])
 review=parse(external(plan['scoring_source_review'],1<<20))
 if (review['passed'] is not True or review['source_manifest_sha256']!=sf['manifest']['sha256']
     or review['canonical_string_to_int_binding_reviewed'] is not True or review['private_target_reads']!=0
     or review['science_calls']!=0):
  raise ValueError('Independent exact S source review before target access')
 rows=public['binding']['rows']
 if (len(plan['rows'])!=7 or tuple(x['episode_id'] for x in plan['rows'])!=EPISODES
     or tuple(x['participant_id'] for x in plan['rows'])!=PARTICIPANTS):
  raise ValueError('Fixed seven rows and participant order')
 for i,p in enumerate(plan['rows']):
  if (p['descriptor_commitment']!=rows[i]['private_descriptor_commitment']
      or p['window_identity']!=rows[i]['window_identity']
      or p['source_asset_identity']!=rows[i]['source_asset_identity']
      or not p['original_window_root'].startswith(plan['fixed_desktop_window_root']+'/first_window_')
      or p['original_window_root']!=plan['fixed_desktop_window_root']+'/first_window_%02d'%i):
   raise ValueError('Exact existing committed windows without reselection')
 if (DEPENDENCY.parent/'first_target_install_r3').exists():
  raise ValueError('No prior original T or overwrite')
 if source_state(NEW_SHA)!=state:raise ValueError('Frozen G/R dependencies changed')
 return reg,freeze,public['binding'],rp,{'new_G_R':saved,'new_G_admission':gproof,
  'new_R_admission':rproof,'scoring_source_files':scoring,
  'scoring_review':plan['scoring_source_review'],'scoring_source':sf}
def requests(plan):
 result=[]
 for i,p in enumerate(plan['rows']):
  result.append({'id':i+1,'index':i,'mode':-1,'episode_id':p['episode_id'],
   'request':{'host':'desktop','path':p['original_window_root']+'/private/TARGET_RETURN.json','offset':0,'limit':65536}})
 for i,p in enumerate(plan['rows']):
  for m in range(4):
   result.append({'id':8+4*i+m,'index':i,'mode':m,'episode_id':p['episode_id'],
    'request':{'host':'desktop','path':p['original_window_root']+'/private/targets/%d.raw'%m,'offset':0,'limit':65536}})
 return result
def response_value(raw):
 if raw.get('isError') is not False or raw.get('structuredContent') is not None:
  raise ValueError('Exact complete original MCP text return, not a summary')
 c=raw['content']
 if len(c)!=1 or c[0]['type']!='text':raise ValueError('One complete source return')
 return parse(c[0]['text'].encode())
def assemble(spec,plan,reg,freeze,public,rp,out):
 normals={k:bound_save(out/'GATE_NORMAL'/('NORMAL_'+k.upper()+'.json'),v)
          for k,v in spec['gate_normal'].items()}
 proof=normal(normals,expected_job=spec['gate_job_id'],expected_key=KEYS['gate'])
 request=proof['request']
 if (request['host']!='rog' or request['executable']!='/usr/bin/python3.14'
     or request['args']!=['-I','-B',str(OPERATOR_SOURCE/'target_operator.py'),'--mode','gate','--source-sha',spec['operator_source_manifest_sha256']]):
  raise ValueError('Actual gate executed this exact frozen source')
 from pp_io import tool
 status=tool(external(normals['status'],1<<20))
 gate=parse(external(spec['gate_result'],2<<20))
 gate_stdout=parse(tool(external(normals['logs'],1<<20))['stdout']['text'].encode())
 if (spec['gate_result']['path']!=str(OPERATOR_ROOT/'first_gate_v1/RESULT.json')
     or gate_stdout['passed'] is not True or gate_stdout['mode']!='gate'
     or gate_stdout['error'] is not None or gate_stdout['finalization_errors']
     or gate_stdout['result']!=spec['gate_result']):
  raise ValueError('Actual successful normal returned precisely this gate file pin')
 if (gate['schema']!='ndu.n7.operator-release-gate.v1' or gate['passed'] is not True
     or gate['operator_source_manifest_sha256']!=spec['operator_source_manifest_sha256']
     or gate['release_plan_identity']!=digest(plan) or gate['private_target_reads']!=0
     or gate['requests']!=requests(plan)):
  raise ValueError('Actual completed gate precedes all source acquisitions')
 expected=requests(plan);returns=spec['source_returns']
 if len(returns)!=35:raise ValueError('Every actual attempted source return is retained')
 accepted=[];attempts=[];files=[];bodies={};descriptor_ends=[];payload_begins=[]
 for e,item in zip(expected,returns):
  if ({k:item[k] for k in ('id','index','mode','episode_id','request')}!=e
      or item['gate_result']!=spec['gate_result']
      or item['status']!='RETURNED' or item['started_unix_ms']>item['finished_unix_ms']):
   raise ValueError('Each source request is the predeclared original after the gate')
  original=bound_save(out/'SOURCE_RETURNS'/('%02d.original.json'%e['id']),item['tool_return_original'])
  value=response_value(item['tool_return_original']);body=base64.b64decode(value['data_base64'],validate=True)
  if (set(value)!={'chunk_sha256','data_base64','eof','next_offset','offset','path','size','version'}
      or value['path']!=e['request']['path'] or value['offset']!=0 or value['eof'] is not True
      or value['next_offset']!=len(body) or value['size']!=len(body)
      or not 0<len(body)<=65536 or value['chunk_sha256']!=identity(body)['sha256']
      or type(value['version']) is not str or not value['version']):
   raise ValueError('Whole original source return, exact path/size/SHA/EOF')
  key=(e['index'],e['mode']);bodies[key]=body;source={'path':value['path'],**identity(body)}
  attempt={k:e[k] for k in ('id','index','mode','episode_id','request')}
  attempt.update(status='RETURNED',source=source,tool_return_original=original,
   source_version=value['version'],started_unix_ms=item['started_unix_ms'],
   finished_unix_ms=item['finished_unix_ms'],whole_file_sha_eof_verified=True)
  attempts.append(attempt);accepted.append({'index':key[0],'mode':key[1],'episode_id':e['episode_id'],
   'source':source,'accepted_attempt_id':e['id'],'tool_return_original':original})
  files.append({'index':key[0],'mode':key[1],'source':source,'data_base64':value['data_base64']})
  (descriptor_ends if key[1]==-1 else payload_begins).append(
   item['finished_unix_ms'] if key[1]==-1 else item['started_unix_ms'])
 if max(descriptor_ends)>min(payload_begins):
  raise ValueError('Complete descriptor acquisition band before payload acquisition band')
 for i,row in enumerate(public['rows']):
  body=bodies[i,-1]
  if identity(body)!=row['private_descriptor_commitment']:raise ValueError('Pre-G public descriptor commitment')
  d=parse(body)
  if (set(d)!={'row','source','targets','trace','partial_source'} or d['row']['id']!=EPISODES[i]
      or d['row']['participant_id']!=PARTICIPANTS[i] or d['source']['window_identity']!=row['window_identity']
      or digest(d['source'])!=row['source_asset_identity'] or len(d['targets'])!=4):
   raise ValueError('Original fixed window and source match')
  for m,member in enumerate(d['targets']):
   if (set(member)!={'name','bytes','sha256'} or member['name']!='private/targets/%d.raw'%m
       or identity(bodies[i,m])!={k:member[k] for k in ('bytes','sha256')}):
    raise ValueError('Original target payload, no decoding or reconstruction')
 history={'schema':'ndu.modal4.n7.operator-transfer-history.v2',
  'model_freeze_identity':freeze['identity'],'generation_result':rp['generation_result'],
  'independent_readback_result':rp['independent_readback_result'],
  'source_return_originals_fully_verified_by_root':True,
  'accepted_distinct_originals':{'descriptors':7,'payloads':28},
  'source_host':'desktop','destination_host':'rog',
  'target_sources_acquired_for_transfer_after_R_terminal':True,
  'scientific_generation_before_target_transfer':True,'global_never_exposed_claim':False,
  'model_update_or_test_reselection':0,'source_attempt_history':attempts,
  'accepted_source_originals':accepted,'new7_actual_gate':spec['gate_result'],
  'new7_gate_normal':proof,'operator_source_manifest_sha256':spec['operator_source_manifest_sha256'],
  'no_automatic_retry':True,'scientific_decode_model_encoder_score_calls':0,
  'historical_window_operator_and_annotation_exposure_not_erased':True,
  'cross_host_timestamps_are_diagnostics_not_causality_proof':True,
  'source_link_count_not_independently_measured_by_this_operator':True,
  'source_attempt_order':'seven descriptors then twenty-eight payloads; fixed canonical IDs, parallel within each band'}
 hp=bound_save(out/'OPERATOR_HISTORY.json',history)
 packet={'schema':'ndu.modal4.n7.operator-private-packet.v2',
  'model_freeze_identity':freeze['identity'],
  'independent_readback_result':rp['independent_readback_result'],'operator_history':hp,'files':files}
 pp=bound_save(out/'OPERATOR_PACKET.json',packet)
 return {'schema':'ndu.n7.actual-operator-target-packet.v1','passed':True,
  'operator_source_manifest_sha256':spec['operator_source_manifest_sha256'],
  'release_plan_identity':digest(plan),'history':hp,'packet':pp,
  'source_calls':35,'descriptors':7,'payloads':28,'source_original_bytes':sum(len(x) for x in bodies.values()),
  'target_decode_score_encoder_model_calls':0,'original_n7_T_still_required':True,
  'gate_result':spec['gate_result'],'whole_return_files':35,'no_automatic_retry':True}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--mode',choices=tuple(KEYS),required=True)
 ap.add_argument('--source-sha',required=True);args=ap.parse_args()
 out=OPERATOR_ROOT/('first_gate_v1' if args.mode=='gate' else 'first_assembly_v1')
 os.umask(0o077);out.mkdir(mode=0o700,exist_ok=False);began=time.monotonic()
 failure=None;result=None;errors=[];before=None
 try:
  before=operator_state(args.source_sha);plan=checked_plan()
  spec_raw=sys.stdin.buffer.read((1<<20)+1)
  if len(spec_raw)>1<<20:raise ValueError('Bounded original operator stdin')
  bound_write(out/'INPUT.original.json',spec_raw);spec=parse(spec_raw)
  if spec['operator_source_manifest_sha256']!=args.source_sha:
   raise ValueError('Exact frozen operator source input')
  reg,freeze,public,rp,admitted=admit_barriers(plan)
  if args.mode=='gate':
   admitted_pin=bound_save(out/'BARRIER_ADMISSIONS.json',admitted)
   if set(spec)!={'operator_source_manifest_sha256'}:raise ValueError('Gate has no target-byte input')
   result={'schema':'ndu.n7.operator-release-gate.v1','passed':True,
    'operator_source_manifest_sha256':args.source_sha,'release_plan_identity':digest(plan),
    'independent_barriers':admitted_pin,'private_target_reads':0,
    'new_model_encoder_codec_native_score_calls':0,
    'requests':requests(plan),'source_calls_authorized_after_this_successful_normal':35,
    'historical_exposure_not_erased':True,'no_automatic_followup':True}
  else:result=assemble(spec,plan,reg,freeze,public,rp,out)
  pin=bound_save(out/'RESULT.json',result)
 except BaseException as exc:
  failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
  bound_save(out/'FAILED.json',failure)
 finally:
  try:
   now=operator_state(args.source_sha)
   if now!=before:raise ValueError('Whole operator source changed')
   bound_save(out/'SOURCE_AFTER.json',{'unchanged':True,'files':now,'source_manifest_sha256':args.source_sha})
  except BaseException as exc:errors.append({'type':type(exc).__name__,'message':str(exc)})
  bound_save(out/'PROCESS.json',{'passed':failure is None and not errors,'mode':args.mode,'error':failure,
   'finalization_errors':errors,'elapsed_seconds':time.monotonic()-began,
   'scientific_decode_score_encoder_model_calls':0,'no_automatic_retry':True})
 print(json.dumps({'passed':failure is None and not errors,'mode':args.mode,
  'result':None if result is None else pin,'error':failure,'finalization_errors':errors},
  sort_keys=True,separators=(',',':')))
 return 0 if failure is None and not errors else 1
if __name__=='__main__':raise SystemExit(main())

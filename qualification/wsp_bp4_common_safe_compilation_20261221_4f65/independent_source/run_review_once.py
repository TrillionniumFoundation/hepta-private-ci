from pathlib import Path
import ast,gzip,hashlib,json,os,time,zipfile
from independent_support import checked,need,groups,audit_case,LAWS
from independent_finalize import finalize
BASE=Path('/tmp/hepta-wsp4f65-bp4-common-safe-review-v3-20261221')
OUT=BASE/'postexecution_v1'
ACT=Path('/tmp/hepta-wsp4f65-bp4-common-safe-20261221/execution_v1')
PROTO=Path('/tmp/hepta-wsp4f65-bp4-common-safe-revision-v3-20261221/PROTOCOL_FROZEN.json')
def save(name,z):
 with (OUT/name).open('x') as f:json.dump(z,f,indent=2,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
def main():
 cpu,wall=time.process_time(),time.monotonic();OUT.mkdir(mode=0o700,exist_ok=False)
 save('CLAIM.json',{'key':'wsp4f65-bp4-common-safe-independent-saved-check-20261221-v1','author_worker_reexecution':False})
 result={'status':'INCOMPLETE','new_Actor_DP_Q_head_model_solver_native_parameter_calls':0,'author_source_imports':0,'new_H_numeric_value_decodes':0}
 try:
  raw=PROTO.read_bytes();ph=hashlib.sha256(raw).hexdigest();need(ph=='86b626f53fff6dd1db40d929156d7362f577418dc68bf68fb00b0ac5009e1990','final protocol')
  p=json.loads(raw);pins=list(p['source_pins'].values())+p['all_input_pins']+p['control_dependency_pins']+[p['Python_binary']]
  for z in pins:checked(z)
  pa=json.loads((ACT/'PARENT_RESULT.json').read_bytes());en=json.loads((ACT/'ENTRY_RESULT.json').read_bytes());work=ACT/'worker';w=json.loads((work/'RESULT.json').read_bytes())
  need(hashlib.sha256((ACT/'PARENT_RESULT.json').read_bytes()).hexdigest()=='04648aae8baed4e980e2b533bcb5e028fbe21a51bb118cc72cb54c6436c3039a','actual parent original')
  need(hashlib.sha256((work/'RESULT.json').read_bytes()).hexdigest()=='de1df2d29e43de72a3749c55f677df01289ac458a34c3766ad92cd1b5bab463d','actual worker original')
  for x in (pa,en,w):need(x['scientific_completed'] is True and x['scientific_key']==p['scientific_key'] and x['protocol']['sha256']==ph,'complete same key')
  need(pa['terminal']['reaped'] is True and pa['terminal']['exit_code']==0 and pa['terminal']['timed_out'] is False and pa['terminal_admission']['passed'] is True and pa['terminal_admission']['unknown_partial_work'] is False,'parent terminal admission')
  need(pa['worker_counts']==en['worker_counts']==w['counts']==p['expected_counts'] and all(type(v) is int for v in w['counts'].values()),'exact typed counters')
  manifest=pa['files_before_parent_result'];need(len({z['path'] for z in manifest})==len(manifest),'unique parent files')
  for z in manifest:checked({**z,'path':str(ACT/z['path'])})
  wm=json.loads((work/'OUTPUT_MANIFEST.json').read_bytes());pm={z['path']:z for z in manifest}
  for z in wm['files']:
   v=pm['worker/'+z['path']];need(v['bytes']==z['bytes'] and v['sha256']==z['sha256'],'worker-parent manifest link')
  events=[json.loads(x) for x in (work/'EVENTS.jsonl').read_text().splitlines()]
  need(events[-1]['kind']=='TERMINAL' and events[-1]['scientific_completed'] is True and events[-1]['counts']==w['counts'],'durable terminal')
  need(sum(x['kind']=='CASE_BEGIN' for x in events)==sum(x['kind']=='CASE_COMPLETE' for x in events)==177,'177 paired cases')
  s=json.loads(checked(p['support_binding']));roles=s['input_roles']
  with zipfile.ZipFile(roles['ORIGINAL_REQUIRED_GROUP_ARCHIVE']['path']) as z:
   members=json.loads(z.read('MANIFEST.json'));need(members==s['required_archive_manifest'] and set(z.namelist())==set(members)|{'MANIFEST.json'},'original required archive')
   required=None
   for name,pin in members.items():
    b=z.read(name);need(len(b)==pin['bytes'] and hashlib.sha256(b).hexdigest()==pin['sha256'],'required member')
    if name=='TARGET_ROWS.private.json.gz':required=json.loads(gzip.decompress(b))
  need(len(required)==76984,'complete original required rows')
  recs,keys=groups(work)
  acc=[{'members':[],'plain':g['legal_mask'],'protected':g['legal_mask'],'min':[[None]*6 for _ in LAWS],'where':[[None]*6 for _ in LAWS],'empty_rows':[],'checked_witnesses':set()} for g in recs]
  counts={'saved_A_Fraction_decodes':0,'minimum_comparisons':0,'raw_H_rows_bound':0,'required_rows_joined':0,'exclusion_witnesses_bound':0}
  seen=set();roots=[];offset=0
  with zipfile.ZipFile(roles['INPUT_BUNDLE']['path']) as z:
   for rec in s['cases']:
    b=z.read(rec['world']['name']);pin=rec['world'];need(len(b)==pin['bytes'] and hashlib.sha256(b).hexdigest()==pin['sha256'],'world bytes')
    world=json.loads(gzip.decompress(b))
    roots.append(audit_case(rec,world,required,offset,recs,keys,acc,work,seen,counts));offset+=rec['states']
  need(offset==counts['raw_H_rows_bound']==counts['required_rows_joined']==76984 and counts['saved_A_Fraction_decodes']==578332,'complete independent saved-input counts')
  targets=json.loads(gzip.decompress((work/'ALL_ROOT_ACTION_TARGETS.json.gz').read_bytes()))
  observed,empty=finalize(recs,acc,roots,targets,w['summary'])
  need(json.loads((work/'COMMON_SAFE_GROUP_SUMMARY.json').read_bytes())==observed,'saved standalone summary')
  pre=PROTO.parent/'PRECLAIM_MISSING_PARENT_TOOL_RECEIPT.json'
  need(pre.is_file(),'preclaim failure retained')
  save('EMPTY_PROTECTED_GROUP_CLASSIFICATION.private.json',empty)
  result.update(status='PASS_COMPLETE_SAVED_COMMON_SAFE_REVIEW',protocol_sha256=ph,author_parent_sha256=hashlib.sha256((ACT/'PARENT_RESULT.json').read_bytes()).hexdigest(),author_worker_sha256=hashlib.sha256((work/'RESULT.json').read_bytes()).hexdigest(),frozen_pin_checks=len(pins),actual_files_rehashed=len(manifest),worker_manifest_links=len(wm['files']),original_required_archive_members_hashed=12,group_keys_checked=len(keys),independent_saved_input_counts=counts,summary=observed,empty_protected_classifications=empty,original_preclaim_failure_sha256=hashlib.sha256(pre.read_bytes()).hexdigest(),actual_CPU_seconds=pa['parent_CPU_seconds']+pa['terminal']['child_CPU_seconds'],actual_wall_seconds=pa['parent_wall_seconds'],scope=['All saved BP4 H raw keys, legal masks, baseline actions, original required rows and both saved A tables checked.','No new Actor, DP, Q generation, native head, solver or weight candidate; no author worker/helper replay.','Exact Fraction sign/minimum/set arithmetic is an additional independent verification and its CPU is reported separately.','Empty protected sets exclude this sufficient full-state action-family contract, not every policy capable of improving root value.','Single-row emptiness and cross-member-only emptiness are distinguished. Selected witnesses/root positives do not prove shared-head realizability.','Historical preclaim missing-parent failure preserved separately from the one actual completed child.'])
 except BaseException as exc:result.update(status='REVIEW_FAILED',error={'type':type(exc).__name__,'message':str(exc)});raise
 finally:
  result.update(review_CPU_seconds=time.process_time()-cpu,review_wall_seconds=time.monotonic()-wall)
  save('INDEPENDENT_EXECUTION_REVIEW.json',result);print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()

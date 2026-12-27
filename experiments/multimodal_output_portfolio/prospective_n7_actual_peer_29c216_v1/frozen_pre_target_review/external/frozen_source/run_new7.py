"""One explicit new7 G or independent R. No T/S entry, retry or scheduler."""
from pathlib import Path
import argparse,os,sys,time,traceback,resource,signal,shutil,json
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from new7_common import *
from actor72_io import copy_members,write
from n7_runtime_io import preserve
from n7_artifacts import require_success_archive
from mm4_environment import before,after

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('--stage',choices=('G','R'),required=True)
 for n in ('source-sha','publication-sha','input-sha'):ap.add_argument('--'+n,required=True)
 for n in ('output','publication','input'):ap.add_argument('--'+n,type=Path,required=True)
 a=ap.parse_args();stage=a.stage;spec=STAGES[stage];sha=a.source_sha;out=a.output
 if (Path(__file__).resolve()!=SOURCE/'run_new7.py' or out!=ROOT/spec['output']
     or any(x.is_symlink() for x in (out,*out.parents)) or sys.executable!='/usr/bin/python3.14'
     or tuple(sys.version_info[:3])!=(3,14,4)):
  raise ValueError('Exact isolated source, owned output and frozen ROG Python')
 os.umask(0o077);out.mkdir(mode=0o700,exist_ok=False)
 control=out/'control';science=out/'science';control.mkdir();science.mkdir()
 began=time.monotonic();cpu=time.process_time();failure=None;errors=[];env=None;state=None;study=None;entered=False
 try:
  state=source_state(sha);copy_members(SOURCE,control/'source',state['own'],'SOURCE_MANIFEST.json')
  reg=registration();rid=digest(reg)
  pubraw=read(a.publication,1<<20);inputraw=read(a.input,1<<20)
  if identity(pubraw)['sha256']!=a.publication_sha or identity(inputraw)['sha256']!=a.input_sha:
   raise ValueError('Exact current immutable publication and input')
  write(control/'PUBLICATION.original.json',pubraw);write(control/'INPUT_BINDING.original.json',inputraw)
  pub=parse(pubraw);inp=parse(inputraw)
  if (pub['schema']!='ndu.new7.source-publication.v1' or pub['stage']!=stage
      or pub['source_manifest_sha256']!=sha or pub['registration_identity']!=rid
      or pub['authorize_once']!=spec['key'] or pub['automatic_followup'] is not False
      or pub['T_access_permitted'] is not False or pub['zero_science_qualification_passed'] is not True
      or inp['schema']!='ndu.new7.stage-input.v1' or inp['stage']!=stage
      or inp['source_manifest_sha256']!=sha or inp['registration_identity']!=rid
      or set(inp)!={'schema','stage','source_manifest_sha256','registration_identity'}|({'generation'} if stage=='R' else set())):
   raise ValueError('Frozen candidate stage only, no private-target binding')
  free=shutil.disk_usage(out).free
  if free<spec['minimum_free_bytes']:raise ValueError('Declared disk reserve')
  os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
  resource.setrlimit(resource.RLIMIT_AS,(3<<30,3<<30))
  resource.setrlimit(resource.RLIMIT_CPU,(3900,4000))
  resource.setrlimit(resource.RLIMIT_FSIZE,(spec['archive_bytes'],spec['archive_bytes']))
  resource.setrlimit(resource.RLIMIT_CORE,(0,0))
  save(control/'LIMITS.json',{'free_bytes':free,'minimum_free_bytes':spec['minimum_free_bytes'],
   'address_space_bytes':3<<30,'cpu_seconds':[3900,4000],'work_seconds':spec['work_seconds'],
   'normal_memory_max_bytes':4<<30,'cpu_quota_percent':100,'affinity':sorted(os.sched_getaffinity(0)),
   'upper_bounds_not_measured_costs':True})
  env=before(DEPENDENCY/'vendor_b2',control)
  def timed(sig,frame):raise TimeoutError('Fixed new7 work deadline')
  signal.signal(signal.SIGALRM,timed);signal.setitimer(signal.ITIMER_REAL,spec['work_seconds'])
  def guard():
   if time.monotonic()-began>=spec['work_seconds']:raise TimeoutError('Fixed complete new7 work bound')
  if stage=='G':
   from new7_generate import run
   freeze,admitted,gp,rp=context(reg)
   save(control/'ORIGINAL_N7_G_R_ADMISSION.json',{'G':gp,'R':rp})
   models=candidates(freeze,reg);entered=True
   study=run(freeze,admitted,models,reg,output=science/'generated',sha=sha,guard=guard)
  else:
   from new7_artifacts import admit
   from new7_readback import run
   gen,proof=admit(inp['generation'],'G',sha,reg)
   save(control/'ACTUAL_GENERATION_ADMISSION.json',proof);entered=True
   study=run(gen,reg,generation_root=Path(inp['generation']['root'])/'science/generated',
    output=science/'readback',sha=sha,guard=guard)
  guard()
  save(science/'RESULT.json',{'schema':'ndu.new7.actual-stage-result.v1','passed':True,
   'stage':stage,'source_manifest_sha256':sha,'registration_identity':rid,'study':study,
   'new_training_encoder_private_target_calls':0,'T_access_permitted':False})
 except BaseException as exc:
  failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
  try:save(science/'FAILED.json',failure)
  except BaseException as err:errors.append({'stage':'failure_retention','error':repr(err)})
 finally:
  signal.setitimer(signal.ITIMER_REAL,0)
  if env is not None:
   try:after(env,control)
   except BaseException as exc:errors.append({'stage':'environment_after','error':repr(exc)})
  try:
   current=source_state(sha)
   save(control/'SOURCE_STATE_AFTER.json',{'source_manifest_sha256':sha,'state':current,'unchanged':current==state})
   if current!=state:raise ValueError('Whole own/dependency source changed')
  except BaseException as exc:errors.append({'stage':'source_after','error':repr(exc)})
  try:
   save(science/'PROCESS.json',{'passed':failure is None and not errors,'error':failure,'stage':stage,
    'finalization_errors':list(errors),'stage_body_entered':entered,'elapsed_seconds':time.monotonic()-began,
    'CPU_seconds':time.process_time()-cpu,'peak_RSS_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    'automatic_retry':False,'new_target_body_calls':0})
  except BaseException as exc:errors.append({'stage':'process_retention','error':repr(exc)})
  ar=preserve(science,out/'science.original.zip',spec['archive_bytes'])
  try:require_success_archive(ar)
  except BaseException as exc:errors.append({'stage':'science_archive','error':repr(exc)})
  try:save(control/'SCIENCE_ARCHIVE_RETURN.json',ar)
  except BaseException as exc:errors.append({'stage':'science_archive_receipt','error':repr(exc)})
  outer=preserve(control,out/'control.original.zip',64<<20)
  try:require_success_archive(outer)
  except BaseException as exc:errors.append({'stage':'control_archive','error':repr(exc)})
  receipt={'schema':'ndu.new7.actual-artifact-receipt.v1','stage':stage,'source_manifest_sha256':sha,
   'passed':failure is None and not errors,'error':failure,'finalization_errors':errors,
   'science_archive':ar,'control_archive':outer,'normal_terminal_still_required':True,
   'T_access_permitted':False,'automatic_followup':False,'elapsed_seconds':time.monotonic()-began}
  save(out/'ARTIFACT_RECEIPT.json',receipt)
 print(json.dumps({'passed':receipt['passed'],'stage':stage,'science_archive':ar['archive_record'],
  'control_archive':outer['archive_record'],'error':failure,'finalization_errors':errors,
  'T_access_permitted':False},sort_keys=True,separators=(',',':')))
 return 0 if receipt['passed'] else 1
if __name__=='__main__':raise SystemExit(main())

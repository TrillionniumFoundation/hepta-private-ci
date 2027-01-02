#!/usr/bin/env python3
"""Run only source-bound HOST qualifications; no controller main is executed."""
import contextlib, hashlib, importlib.util, io, json, os, sys, traceback
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1')
SOURCE=ROOT/'source-r2'
OUT=ROOT/'qualification-r2'
BASE=ROOT/'runtime-base-r1/controller/ordinary_task_driver032_functional.py'
def encoded(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(p,x):
 with p.open('xb')as f:f.write(x);f.flush();os.fsync(f.fileno())
def run(name,argv,outname):
 path=SOURCE/name;spec=importlib.util.spec_from_file_location(name[:-3],path);m=importlib.util.module_from_spec(spec);sys.modules[name[:-3]]=m
 spec.loader.exec_module(m);old=sys.argv;sys.argv=[str(path),*argv,'--output',str(OUT/outname)]
 stdout=io.StringIO();stderr=io.StringIO()
 try:
  with contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):m.main()
 finally:
  sys.argv=old;write(OUT/(outname+'.stdout'),stdout.getvalue().encode());write(OUT/(outname+'.stderr'),stderr.getvalue().encode())
 result=json.loads((OUT/outname).read_bytes())
 if result.get('passed')is not True:raise RuntimeError('qualification did not pass '+outname)
 return {'source':pin(path),'result':pin(OUT/outname),'checks':result.get('checks'),'expected_refusals':result.get('expected_refusals')}
def main():
 OUT.mkdir(mode=0o700,exist_ok=False);(ROOT/'tmp').mkdir(mode=0o700,exist_ok=True);os.environ['TMPDIR']=str(ROOT/'tmp')
 rows=[run('qualify_readonly032.py',['--base',str(BASE)],'READONLY-RESULT.json'),
  run('qualify_controls032.py',['--entry',str(SOURCE/'readonly_controller032.py'),'--base',str(BASE)],'CONTROLS-RESULT.json'),
  run('qualify_wireless032.py',['--entry',str(SOURCE/'readonly_controller032.py')],'WIRELESS-RESULT.json')]
 result={'schema':'hepta.readonly032.complete-host-qualification.v1','passed':True,'qualifications':rows,
  'phone_operations':0,'adb_operations':0,'subprocesses':0,'production_mutex_touched':False,
  'controller_main_executed':False,'current_phone_idle_verified':False,'original_owner_recovery_verified':False,
  'signed032_installed':False,'app_initial_view_passes_claimed':0,
  'actual_source_delivery':pin(ROOT/'SOURCE-DELIVERY-r2.json'),
  'entry':pin(SOURCE/'readonly_controller032.py'),'base':pin(BASE)}
 write(OUT/'RESULT.json',encoded(result));print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':
 try:main()
 except BaseException as e:
  OUT.mkdir(mode=0o700,exist_ok=True)
  if not (OUT/'FAILURE.json').exists():write(OUT/'FAILURE.json',encoded({'passed':False,'error':type(e).__name__+': '+str(e),
   'traceback':traceback.format_exc(),'phone_operations':0}))
  raise

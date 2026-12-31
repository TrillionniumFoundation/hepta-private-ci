"""Fresh subprocess for the original real V6 owned-container controls.

The 1-second deadline is a fixture stimulus; no producer or feature budget changes.
"""
from pathlib import Path
import json,os,subprocess,sys
HIA=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HIA))
import sqlite_durable_session_v6_ci as M
mode,name,engine,image,root=sys.argv[1:]
assert mode in ('normal','guarded-signal','deadline','pending-start')
ROOT=Path(root).resolve(strict=True)
output=ROOT/mode
output.mkdir()
run=M.P.Build(output)
run.report={'schema':'v6-owned-container-real-fixture.v1','fixture_only':True,'status':'running','commands':[]}
sleep=0 if mode=='normal' else 120
action='create'
argv=[engine,action,'--name',name,'--label','hepta.v6.owner='+name,'--network','none',
      '--cpus','2','--memory','4g',image,'/usr/bin/python3','-I','-B','-c',
      'import time;print("container-ready",flush=True);time.sleep('+str(sleep)+')']
code=1
try:
    M.owned_container(run,Path(engine),name,image,argv,timeout=1 if mode=='deadline' else 130)
    run.report['status']='completed'
    code=0
except M.ContainerCancelled as error:
    run.report.update(status='cancelled',signal=error.signum)
    code=128+error.signum
except subprocess.TimeoutExpired:
    run.report['status']='timed_out'
    code=124
except BaseException as error:
    run.report.update(status='failed',error=repr(error))
finally:
    M.P.save(output/'result.json',run.report)
raise SystemExit(code)

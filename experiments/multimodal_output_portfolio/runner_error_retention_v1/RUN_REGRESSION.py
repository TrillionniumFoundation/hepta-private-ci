"""One local stdlib-only fault suite; no historical scientific entry."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import unittest

ROOT=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_CPU,(30,30))
def alarm_handler(signum,frame):
    raise TimeoutError('local regression wall cap 60 seconds')
signal.signal(signal.SIGALRM,alarm_handler)
signal.alarm(60)
freeze=json.loads((ROOT/'REGRESSION_FREEZE.json').read_bytes())
def sources():
    rows=[]
    for item in freeze['sources']:
        data=(ROOT/item['path']).read_bytes()
        row={'path':item['path'],'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
        assert row=={k:item[k] for k in row}
        rows.append(row)
    return rows
before=sources()
started=time.monotonic()
intent={'schema':'hepta.runner-retention.local-regression-intent.v2','pid':os.getpid(),'source_before':before,'freeze_sha256':hashlib.sha256((ROOT/'REGRESSION_FREEZE.json').read_bytes()).hexdigest(),'test_count':28,'real_child_count_upper_bound':1,'real_child_timeout_seconds':2,'scientific_entries':0,'H':0,'started_monotonic':started}
with (ROOT/'REGRESSION_STARTED.json').open('x') as f:
    json.dump(intent,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
records=[]
class Result(unittest.TextTestResult):
    def startTest(self,test):
        super().startTest(test);records.append({'test':test.id(),'status':'STARTED'})
    def addSuccess(self,test):
        super().addSuccess(test);records[-1]['status']='PASS'
    def addFailure(self,test,err):
        super().addFailure(test,err);records[-1].update(status='FAIL',exception=''.join(traceback.format_exception(*err)))
    def addError(self,test,err):
        super().addError(test,err);records[-1].update(status='ERROR',exception=''.join(traceback.format_exception(*err)))
result=None;first_error=None
try:
    spec=importlib.util.spec_from_file_location('retention_fault_tests',ROOT/'tests/test_retention.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    suite=unittest.defaultTestLoader.loadTestsFromModule(module)
    assert suite.countTestCases()==28
    result=unittest.TextTestRunner(verbosity=2,resultclass=Result).run(suite)
except BaseException as exc:
    first_error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
after=sources();signal.alarm(0)
output={'schema':'hepta.runner-retention.local-regression-actual.v2','complete':first_error is None and result is not None and result.wasSuccessful() and len(records)==28,'records':records,'first_error':first_error,'source_before':before,'source_after':after,'sources_unchanged':before==after,'elapsed_seconds':time.monotonic()-started,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'real_child_count':1 if any(x['test'].endswith('test_real_small_child_timeout_keeps_both_prefixes') for x in records) else 0,'real_child_timeout_seconds':2,'real_child_scope':'literal stdout/stderr then timeout; zero descendants started by the fixture','scientific_entries':0,'Rust':0,'Torch':0,'H':0,'ordinary_refs_written':0,'limits':{'wall_seconds':60,'cpu_seconds':30,'address_space_bytes':536870912}}
data=(json.dumps(output,indent=2)+'\n').encode()
with (ROOT/'REGRESSION_RESULT.json').open('xb') as f:
    f.write(data);f.flush();os.fsync(f.fileno())
print(json.dumps({'complete':output['complete'],'tests':len(records),'passed':sum(x['status']=='PASS' for x in records),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'elapsed_seconds':output['elapsed_seconds']}))
raise SystemExit(0 if output['complete'] else 1)

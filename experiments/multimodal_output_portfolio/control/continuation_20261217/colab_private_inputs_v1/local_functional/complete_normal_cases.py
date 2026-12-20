#!/usr/bin/env python3
"""Complete only old/new ordinary-path fixtures after the private roundtrip passed."""
import ast
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import sys
import time
import traceback
import uuid
ROOT=Path(__file__).resolve().parent
PACKAGE=ROOT.parent/'colab_private_inputs_v1'
OUT=ROOT/'normal_completion'
REMOTE=Path('/content')/('hepta-normal-local-only-'+uuid.uuid4().hex)
START=time.monotonic()
CHECKS=[]
EVENTS=[]
CONTENT_CREATED=False
def sha(body): return hashlib.sha256(body).hexdigest()
def save(name,value):
    path=OUT/name
    body=value if isinstance(value,bytes) else json.dumps(value,sort_keys=True,indent=2).encode()+b'\n'
    with path.open('xb') as f: f.write(body)
    os.chmod(path,0o600)
def check(name,actual,expected=True):
    ok=actual==expected
    CHECKS.append({'name':name,'passed':ok,'actual':actual,'expected':expected})
    if not ok: raise AssertionError(name)
def load(name,path):
    s=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(s);sys.modules[name]=m;s.loader.exec_module(m)
    return m
class NoCloudImports:
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'colab_cli','google','requests','socket'}:
            raise RuntimeError('LOCAL_TEST_FORBIDS_CLOUD_OR_NETWORK_IMPORT:'+fullname)
        return None
class MockProvider:
    def __init__(self,profile): self.profile=profile;self.calls=0
    def read_bytes(self,path):
        p=Path(path);check('mock_read_own_fixture',p.is_relative_to(REMOTE));return p.read_bytes()
    def close(self): pass
    def execute(self,job,wrapper,output_hook):
        self.calls+=1
        capture=io.StringIO()
        with redirect_stdout(capture):
            exec(compile(wrapper,'<unchanged-normal-runner-local-fixture>','exec'),{'__name__':'local_mock_kernel'})
        text=capture.getvalue()
        output_hook({'output_type':'stream','name':'stdout','text':text})
        EVENTS.append({'job_id':job['job_id'],'wrapper_sha256':sha(wrapper.encode()),'stdout':text})
        return []
def main():
    global CONTENT_CREATED
    OUT.mkdir(mode=0o700,exist_ok=False);os.umask(0o077);sys.dont_write_bytecode=True
    for kind,limit in ((resource.RLIMIT_AS,1<<30),(resource.RLIMIT_FSIZE,4<<20),
                       (resource.RLIMIT_NOFILE,128),(resource.RLIMIT_CORE,0)):
        resource.setrlimit(kind,(limit,limit))
    resource.setrlimit(resource.RLIMIT_CPU,(15,16))
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('LOCAL_NORMAL_18_SECONDS')))
    signal.alarm(18);sys.meta_path.insert(0,NoCloudImports())
    load('colab_private_protocol',PACKAGE/'postimage/colab_private_protocol.py')
    old=load('colab_old_normal_completion',PACKAGE/'preimage/hepta_colab.py')
    new=load('colab_new_normal_completion',PACKAGE/'postimage/hepta_colab.py')
    if not Path('/content').exists(): Path('/content').mkdir(mode=0o700);CONTENT_CREATED=True
    REMOTE.mkdir(mode=0o700)
    code='from pathlib import Path\nimport json,resource\nPath("result.json").write_text(json.dumps({"message":"legacy-normal-ok","fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE))},sort_keys=True))\nprint("normal complete")\n'
    results=[]
    for label,module in (('old',old),('new',new)):
        profile=module.Profile(name='local-'+label,session_name='mock-'+label,
            state_file=str(OUT/('unused-'+label+'.json')),endpoint='mock-'+label,
            kernel_id='kernel-'+label,session_id='session-'+label,remote_root=str(REMOTE/label),
            max_artifact_bytes=4<<20,max_output_bytes=1<<20,expected_account_email='local-fixture@example.invalid')
        ledger=module.Ledger(OUT/('ledger-'+label));provider=MockProvider(profile)
        engine=module.Engine(profile,ledger,provider_factory=lambda _p:provider)
        job=engine.submit('normal-key-'+label,code,('result.json',),60)
        check(label+':submit_idempotent',engine.submit('normal-key-'+label,code,('result.json',),60)['job_id'],job['job_id'])
        final=engine.run(job['job_id']);save(label+'.final.json',final)
        check(label+':succeeded',final['state'],'succeeded')
        check(label+':single_dispatch',final['submit_attempts'],1)
        check(label+':child_stopped',final['cloud_receipt']['cloud_execution_stopped'])
        check(label+':group_gone',final['cloud_receipt']['cloud_process_group_alive'],False)
        check(label+':one_runner_wrapper',provider.calls,1)
        engine.run(job['job_id']);check(label+':no_redispatch',provider.calls,1)
        target=OUT/(label+'.result.json')
        receipt=engine.fetch(job['job_id'],'result.json',str(target))
        check(label+':normal_fetch_verified',receipt['verified'])
        results.append(target.read_bytes())
        with ledger.connection() as db:
            save(label+'.ledger_events.json',[dict(r) for r in db.execute('SELECT seq,event,details_json FROM events ORDER BY seq')])
    check('old_new_normal_artifact_same',sha(results[0]),sha(results[1]))
    check('normal_child_fsize_matches_declared_profile',json.loads(results[0])['fsize'],[4<<20,4<<20])
    def method(path,function):
        t=ast.parse(path.read_text());c=next(n for n in t.body if isinstance(n,ast.ClassDef) and n.name=='OfficialSDKProvider')
        return ast.dump(next(n for n in c.body if isinstance(n,ast.FunctionDef) and n.name==function),include_attributes=False)
    check('ordinary_control_write_method_unchanged',method(PACKAGE/'preimage/hepta_colab.py','write_bytes'),method(PACKAGE/'postimage/hepta_colab.py','write_bytes'))
    pins=json.loads((PACKAGE/'DELIVERY.json').read_bytes())['payloads']
    for row in pins:
        check('frozen_package_unchanged:'+row['name'],sha((PACKAGE/row['name']).read_bytes()),row['sha256'])
    check('no_sdk_auth_imports',not any(k.split('.')[0] in {'colab_cli','google','requests'} for k in sys.modules))
if __name__=='__main__':
    error=None
    try: main()
    except BaseException as e: error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    finally:
        signal.alarm(0)
        if OUT.exists():
            if REMOTE.exists(): shutil.copytree(REMOTE,OUT/'local_remote_fixture_originals');shutil.rmtree(REMOTE)
            if CONTENT_CREATED:
                try: Path('/content').rmdir()
                except OSError: pass
            report={'schema':'colab-private-normal-completion-v1','passed':error is None,
                'engineering_wall_seconds':time.monotonic()-START,'check_count':len(CHECKS),
                'checks_passed':sum(x['passed'] for x in CHECKS),'error':error,
                'actual_local_benign_children':2,'mock_cloud_transport':True,'cloud_operations':0,
                'no_private_roundtrip_repeated':True,'self_alarm_seconds':18,
                'external_watchdog':'timeout TERM 21s + KILL 1s','profile_artifact_cap_bytes':4<<20,
                'inherited_fsize_hard_bytes':4<<20,'cgroup_enforced':False}
            save('CHECKS.json',CHECKS);save('MOCK_EVENTS.json',EVENTS);save('RESULT.json',report)
            print(json.dumps(report))
    raise SystemExit(0 if error is None else 1)

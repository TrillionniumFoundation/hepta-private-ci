"""One real Rust private-consumer test with independent journal accounting."""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import resource
import sqlite3
import subprocess
import sys
import time
import traceback
import xml.etree.ElementTree as ET

ROOT = Path('/home/qq/hepta-native-generator-3aaa-20261227')
REPO = ROOT / 'repo-v2'
EVIDENCE = ROOT / 'evidence/service-v1'
PROTOCOL = ROOT / 'QUALIFICATION_PROTOCOL_V1.json'
CONSUMER = Path('/home/qq/hepta-q32-consumer-3aaa-20261226/consumer.py')
OPERATOR = Path('/home/qq/hepta-q32-consumer-3aaa-20261226/qualification-v2/OPERATOR_CONFIG.json')
INTERPRETER = Path('/usr/bin/python3.14')
INTERPRETER_SHA = '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
JUST = '/home/qq/hepta-head-bank-3aaa-20261226/bin/just'
EVIDENCE.mkdir(mode=0o700)
SPOOL = EVIDENCE / 'spool'
SPOOL.mkdir(mode=0o700)
protocol = json.loads(PROTOCOL.read_text())
started = time.monotonic_ns()
report = {'schema':'hepta.native-generator.service-qualification.v3','passed':False,
    'protocol_sha256':hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
    'new_native_calls':None,'historical_observations':None,'post_release_rejections':0,
    'confirmed_native_observations':0,'native_attempt_lower_bound':0,
    'planned_native_calls':protocol['new_native_calls'], 'automatic_retries':0}
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def write(name, value):
    (EVIDENCE/name).write_text(json.dumps(value, indent=2, sort_keys=True)+'\n')
def journal_row(operator):
    path = Path(operator['journal_root'])/'operations.sqlite'
    with sqlite3.connect(f'file:{path}?mode=ro', uri=True) as db:
        rows=db.execute('SELECT request,phase,detail FROM operations WHERE id=?',
            (protocol['request_id'],)).fetchall()
    return [{'request':json.loads(a),'phase':b,'detail':json.loads(c)} for a,b,c in rows]

try:
    assert sha(CONSUMER.read_bytes())==protocol['consumer_sha256']
    assert sha(OPERATOR.read_bytes())==protocol['operator_config_sha256']
    assert sha(INTERPRETER.read_bytes())==INTERPRETER_SHA
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()
    assert head==protocol['repository_revision']
    operator=json.loads(OPERATOR.read_text())
    before=journal_row(operator);write('JOURNAL_BEFORE.json',before)
    assert before==[], 'request already exists; no execution permitted by this qualification'
    config={'interpreter':str(INTERPRETER),'interpreter_sha256':INTERPRETER_SHA,
        'consumer_script':str(CONSUMER),'operator_config':str(OPERATOR),
        'operator_config_sha256':protocol['operator_config_sha256'],'spool_root':str(SPOOL)}
    config_path=EVIDENCE/'QUALIFICATION_CONFIG.json'
    with config_path.open('x') as file:
        os.chmod(config_path,0o600)
        json.dump(config,file,sort_keys=True,separators=(',',':'))
    paths=sorted((REPO/'codex-rs/hepta-agentd/src').glob('native_generator*.rs'))
    paths += [REPO/'codex-rs/hepta-agentd/src/lib.rs',REPO/'codex-rs/hepta-agentd/src/plasticity_runtime.rs',
        REPO/'codex-rs/hepta-agentd/src/plasticity_runtime_lifetime_tests.rs']
    report['source_inputs']=[{'path':str(p.relative_to(REPO)),'sha256':sha(p.read_bytes()),
        'bytes':p.stat().st_size} for p in paths]
    env=dict(os.environ,PATH='/home/qq/.cargo/bin:/usr/bin:/bin',RUSTUP_TOOLCHAIN='1.96.0',
        RUSTUP_AUTO_INSTALL='0',CARGO_NET_OFFLINE='true',CARGO_BUILD_JOBS='2',
        CARGO_TARGET_DIR=str(ROOT/'target'),TMPDIR=str(ROOT/'tmp'),
        HEPTA_NATIVE_GENERATOR_QUALIFICATION_CONFIG=str(config_path))
    command=[JUST,'test','-p','codex-hepta-agentd','--lib','--test-threads','1',
        '--retries','0','--run-ignored','ignored-only','-E',
        'test(native_generator::transport::tests::actual_private_consumer_roundtrip_and_historical_replay)']
    report['argv']=command
    usage=resource.getrusage(resource.RUSAGE_CHILDREN);test_started=time.monotonic_ns()
    write('RESULT.json',report)
    with (EVIDENCE/'TEST.stdout').open('wb') as out,(EVIDENCE/'TEST.stderr').open('wb') as err:
        result=subprocess.run(command,cwd=REPO/'codex-rs',env=env,stdout=out,stderr=err)
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    report.update(test_exit_code=result.returncode,test_wall_ns=str(time.monotonic_ns()-test_started),
        child_user_seconds=after.ru_utime-usage.ru_utime,child_system_seconds=after.ru_stime-usage.ru_stime,
        aggregate_child_maxrss_kib=after.ru_maxrss)
    after_rows=journal_row(operator);write('JOURNAL_AFTER.json',after_rows)
    report['journal_after_phases']=[r['phase'] for r in after_rows]
    if after_rows:
        row=after_rows[0]
        observed=row['detail'].get('calls',row['detail'].get('completed',[]))
        report['known_call_observations']=len(observed)
        report['confirmed_native_observations']=len(observed)
        report['native_attempt_lower_bound']=len(observed)
        report['inflight_index']=row['detail'].get('index')
        report['unknown_native_invocation']=row['phase']=='invoking'
        report['native_attempt_upper_bound']=len(observed)+(1 if row['phase']=='invoking' else 0)
        if row['phase'] in ('complete','releasing'):
            report['new_native_calls']=len(observed)
        if (SPOOL/'QUALIFICATION.json').exists():
            report['historical_observations']=json.loads((SPOOL/'QUALIFICATION.json').read_text()).get('replayed_observations')
    assert result.returncode==0, 'actual Rust test failed; inspect immutable attempt and pending fence'
    assert len(after_rows)==1 and after_rows[0]['phase']=='complete'
    observation=after_rows[0]['detail']
    assert observation['request_sha256']==protocol['request_sha256']
    assert observation['outcome']=='observed' and observation['planned_calls_complete'] is True
    assert observation['release']['released'] is True
    assert [r['value'] for r in observation['calls']]==protocol['expected_values']
    assert all(r['status']=='returned' for r in observation['calls'])
    receipt=json.loads((SPOOL/'QUALIFICATION.json').read_text())
    assert receipt['passed'] is True and receipt['actual_call_observations']==4
    assert receipt['replayed_observations']==4
    directory=SPOOL/protocol['request_sha256']
    assert sha((directory/'REQUEST.json').read_bytes())==protocol['request_sha256']
    assert json.loads((directory/'STDOUT.json').read_text())==observation
    report['new_native_calls']=4
    report['historical_observations']=4
    junit=REPO/'codex-rs/target/nextest/local/junit.xml'
    (EVIDENCE/'JUNIT.xml').write_bytes(junit.read_bytes())
    root=ET.fromstring(junit.read_bytes())
    cases=root.findall('.//testcase')
    assert len(cases)==1 and not cases[0].findall('failure') and not cases[0].findall('error')
    spec=importlib.util.spec_from_file_location('pinned_private_consumer_qualification',CONSUMER)
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    assert sha(CONSUMER.read_bytes())==protocol['consumer_sha256']
    service=module.service_for(module.load_config(str(OPERATOR),protocol['operator_config_sha256']))
    try:
        try:
            rejected=service.invoke_lease(observation['lease'],'plasticity_delta',[0,0,0,0,0,0])
            write('POST_RELEASE.json',{'unexpected_response':rejected})
            raise AssertionError('released lease unexpectedly accepted')
        except Exception as error:
            write('POST_RELEASE.json',{'type':type(error).__name__,'message':str(error)})
            assert getattr(error,'code',None)=='E_HIA_LEASE', str(error)
            report['post_release_rejections']=1
    finally:
        service.close()
    executable=Path(receipt['test_executable'])
    assert executable.resolve().is_relative_to(ROOT)
    with executable.open('rb') as file:
        assert file.read(4)==b'\x7fELF'
        file.seek(0)
        executable_sha256=hashlib.file_digest(file,'sha256').hexdigest()
    assert executable_sha256==receipt['test_executable_sha256']
    report['actual_test_executable']={'path':str(executable),'bytes':executable.stat().st_size,'sha256':executable_sha256}
    report['scope']=protocol['scope']
    report['passed']=True
except BaseException:
    report['error']=traceback.format_exc()
finally:
    report['whole_qualification_wall_ns']=str(time.monotonic_ns()-started)
    report['evidence_files']=[{'path':str(p.relative_to(EVIDENCE)),'bytes':p.stat().st_size,
        'sha256':sha(p.read_bytes())} for p in sorted(EVIDENCE.rglob('*')) if p.is_file() and p.name!='RESULT.json']
    write('RESULT.json',report)
    print(json.dumps({'passed':report['passed'],'evidence':str(EVIDENCE),'error':report.get('error')}),flush=True)
raise SystemExit(0 if report['passed'] else 1)

"""One execution of six filesystem controls, with bounded output and complete wait4."""
import ast
import datetime
import hashlib
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parent.parent
QUAL = BASE / 'qualification'

def pin(path):
    raw = path.read_bytes()
    return {'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest()}

def enc(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()

def create(path, raw):
    with path.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())

def main():
    prefix = time.monotonic()
    request = json.loads((QUAL/'CONTROL_REQUEST_V2.json').read_bytes())
    assert request['maximum_executions'] == 1
    assert not (QUAL/'actual_v2').exists()
    assert not (QUAL/'ROOT_CONTROL_ADMISSION_V2.json').exists()
    before = {n:pin(BASE/n) for n in request['source_files']}
    assert before == request['source_files']
    freeze = json.loads((BASE/'source/SOURCE_FREEZE_ACTIONS_V2.json').read_bytes())
    prior = json.loads((BASE/'review_basis/SOURCE_FREEZE_ACTIONS_V1.json').read_bytes())
    assert len(freeze['files']) == 24 and set(prior['files']) == set(freeze['files'])
    assert all(pin(BASE/'source'/n) == p for n,p in freeze['files'].items())
    same = [n for n in freeze['files'] if freeze['files'][n] == prior['files'][n]]
    assert len(same) == 23 and sum(n.startswith('science/') for n in same) == 16
    def read_ast(path):
        tree = ast.parse(path.read_text())
        node = next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name == 'read')
        return ast.dump(node, include_attributes=False)
    assert read_ast(BASE/'review_basis/actions_once_v1.py.txt') == read_ast(BASE/'source/actions_once.py')
    exe = Path(sys.executable).resolve(strict=True)
    exe_before = pin(exe)
    argv = [str(exe)] + request['argv_after_executable']
    outer = QUAL/'outer_actual_v2'
    outer.mkdir(mode=0o700, exist_ok=False)
    create(QUAL/'ROOT_CONTROL_ADMISSION_V2.json', enc({
        'schema':'pft.rankone.os-release.root-control-admission.v2', 'admitted':True,
        'executions_allowed':1, 'automatic_retry':False,
        'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'argv':argv, 'cwd':str(BASE), 'source_before':before,
        'runtime':{'version':sys.version,'path':str(exe),**exe_before},
        'limits':request['limits'], 'source_freeze_24_verified':True,
        'unchanged_owned_sources':23, 'unchanged_science_sources':16,
        'generic_read_ast_unchanged':True, 'kill_after_seconds':9,
        'complete_observation_deadline_seconds':10, 'old_ci_or_model_replayed':False}))
    result = {'schema':'pft.rankone.os-release.root-control-terminal.v2',
        'argv':argv,'cwd':str(BASE),'popen_attempted':0,'popen_returned':0,
        'wait4_returned':False,'terminal_unknown':False,'normal_exit':False,
        'automatic_retry':False,'errors':[],'source_before':before,
        'executable_before':exe_before,'stdout_truncated':False,'stderr_truncated':False,
        'kill_sent':False}
    output = {'stdout':bytearray(),'stderr':bytearray()}
    observed = {'stdout':0,'stderr':0}
    caps = {'stdout':65536,'stderr':16384}
    child = None
    selection = selectors.DefaultSelector()
    started = time.monotonic()
    reaped = False
    try:
        result['popen_attempted'] = 1
        child = subprocess.Popen(argv,cwd=BASE,stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True,
            close_fds=True,env={'PATH':str(exe.parent),'LANG':'C.UTF-8'})
        result.update(popen_returned=1,pid=child.pid)
        for name in output:
            stream = getattr(child,name)
            os.set_blocking(stream.fileno(),False)
            selection.register(stream,selectors.EVENT_READ,name)
        while True:
            elapsed = time.monotonic()-started
            if elapsed >= 9 and not reaped and not result['kill_sent']:
                os.killpg(child.pid,signal.SIGKILL)
                result['kill_sent'] = True
                result['errors'].append('EXTERNAL_LIFETIME_LIMIT')
            if elapsed >= 10:
                result['terminal_unknown'] = not reaped
                result['errors'].append('EXTERNAL_OBSERVATION_DEADLINE')
                break
            for key,_ in selection.select(timeout=min(0.02,10-elapsed)):
                name = key.data
                raw = os.read(key.fileobj.fileno(),4096)
                if not raw:
                    selection.unregister(key.fileobj); key.fileobj.close(); continue
                observed[name] += len(raw)
                left = caps[name]-len(output[name])
                output[name].extend(raw[:left])
                if len(raw) > left:
                    result[name+'_truncated'] = True
                    if not reaped and not result['kill_sent']:
                        os.killpg(child.pid,signal.SIGKILL)
                        result['kill_sent'] = True
                        result['errors'].append(name.upper()+'_CAP')
            if not reaped:
                pid,status,usage = os.wait4(child.pid,os.WNOHANG)
                if pid:
                    reaped = True
                    child.returncode = os.waitstatus_to_exitcode(status)
                    result.update(wait4_returned=True,raw_wait_status=status,
                        exit_code=child.returncode,normal_exit=os.WIFEXITED(status),
                        child_cost={'user_seconds':usage.ru_utime,'system_seconds':usage.ru_stime,
                            'cpu_seconds':usage.ru_utime+usage.ru_stime,'maxrss_kib':usage.ru_maxrss})
            if reaped and not selection.get_map(): break
    except BaseException as error:
        result['errors'].append({'type':type(error).__name__,'message':str(error)[:256]})
        result['terminal_unknown'] = child is not None and not reaped
        if child is not None and not reaped and not result['kill_sent']:
            try:
                os.killpg(child.pid,signal.SIGKILL); result['kill_sent'] = True
            except ProcessLookupError: pass
    finally:
        result['child_lifetime_observed_seconds'] = time.monotonic()-started
        for key in list(selection.get_map().values()):
            selection.unregister(key.fileobj); key.fileobj.close()
        selection.close()
        for name in output:
            raw = bytes(output[name]); create(outer/(name+'.txt'),raw)
            result[name] = {'bytes':len(raw),'observed_bytes':observed[name],
                'sha256':hashlib.sha256(raw).hexdigest()}
        result['source_after'] = {n:pin(BASE/n) for n in before}
        result['executable_after'] = pin(exe)
        result['source_unchanged'] = result['source_after'] == before
        result['runtime_unchanged'] = result['executable_after'] == exe_before
        record = QUAL/'actual_v2/CONTROLS_V2.json'
        result['control_result'] = pin(record) if record.is_file() else None
        if record.is_file():
            raw = record.read_bytes()
            result['result_equals_stdout'] = raw == bytes(output['stdout'])
            parsed = json.loads(raw)
            result['six_controls_completed'] = parsed.get('completed') is True and len(parsed.get('cases',[])) == 6 and all(c['passed'] for c in parsed['cases'])
        result['completed'] = bool(reaped and result.get('exit_code') == 0 and
            result.get('six_controls_completed') and result.get('result_equals_stdout') and
            result['source_unchanged'] and result['runtime_unchanged'] and not result['errors'] and
            not result['stdout_truncated'] and not result['stderr_truncated'])
        usage = resource.getrusage(resource.RUSAGE_SELF)
        result['parent_cost_before_final_output'] = {'wall_seconds':time.monotonic()-prefix,
            'user_seconds':usage.ru_utime,'system_seconds':usage.ru_stime,'maxrss_kib':usage.ru_maxrss}
        result['retained_bytes_excluding_terminal'] = sum(map(len,output.values())) + (result['control_result']['bytes'] if result['control_result'] else 0)
        raw = enc(result)
        assert len(raw) <= 16384
        assert len(raw) + result['retained_bytes_excluding_terminal'] <= 163840
        create(outer/'ROOT_CONTROL_TERMINAL_V2.json',raw)
        print(json.dumps({'completed':result['completed'],'exit_code':result.get('exit_code'),
            'terminal_unknown':result['terminal_unknown'],'child_cost':result.get('child_cost'),
            'child_lifetime_observed_seconds':result['child_lifetime_observed_seconds'],
            'retained_bytes':len(raw)+result['retained_bytes_excluding_terminal'],
            'terminal_identity':pin(outer/'ROOT_CONTROL_TERMINAL_V2.json')},sort_keys=True))
    return 0 if result['completed'] else 1

if __name__ == '__main__':
    raise SystemExit(main())

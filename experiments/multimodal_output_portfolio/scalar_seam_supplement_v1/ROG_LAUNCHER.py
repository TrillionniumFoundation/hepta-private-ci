"""One create-only deployment and one in-process module entry; no subprocess."""
import ast
import hashlib
import importlib
import json
import os
from pathlib import Path
import runpy
import stat
import sys
import time
import traceback

ROOT=Path('/home/qian-qi/ndu-scalar-envelope-seam-282018-v1')
PYTHON=Path('/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python')
CAP=262144
started=time.monotonic()
state={'schema':'ndu.scalar-envelope.seam-rog-launch.v1','complete':False,'first_error':None,
       'cleanup_errors':[],'created_files':[],'deployment_attempts':0,'root_created':False,
       'ast_files':0,'runpy_attempts':0,
       'subprocesses':0,'deployment_before':[],'deployment_after':[],'output_index':[],
       'runtime_before':{},'runtime_after':{},'candidate_exit_code':None}


def error(where,exc,cleanup=False):
    row={'where':where,'type':type(exc).__name__,'message':str(exc),
         'traceback':traceback.format_exc()}
    if state['first_error'] is None and not cleanup: state['first_error']=row
    else: state['cleanup_errors'].append(row)


def identity(path,cap):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    primary=None
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size>cap:
            raise RuntimeError('ordinary bounded file required: '+str(path))
        h=hashlib.sha256(); size=0
        while True:
            block=os.read(fd,65536)
            if not block: break
            size+=len(block)
            if size>cap: raise RuntimeError('file read cap')
            h.update(block)
        after=os.fstat(fd)
        fields=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        if fields(before)!=fields(after) or size!=after.st_size:
            raise RuntimeError('file changed during identity read')
        return {'bytes':size,'sha256':h.hexdigest(),'metadata':list(fields(after))}
    except BaseException as exc:
        primary=exc
        raise
    finally:
        try: os.close(fd)
        except BaseException as exc:
            if primary is None: raise
            error('identity:'+str(path)+':close',exc,cleanup=True)


def write_new(path,raw,readonly=False):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    if readonly: state['created_files'].append(str(path.relative_to(ROOT)))
    primary=None
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if n<=0: raise OSError('short deployment write')
            view=view[n:]
        if readonly: os.fchmod(fd,0o444)
        os.fsync(fd)
    except BaseException as exc:
        primary=exc
        raise
    finally:
        try: os.close(fd)
        except BaseException as exc:
            if primary is None: raise
            error('write_new:'+str(path)+':close',exc,cleanup=True)


payload=None; manifest=None
try:
    if not sys.dont_write_bytecode or not sys.flags.isolated:
        raise RuntimeError('launcher requires -I -B at interpreter start')
    if not os.path.samefile(sys.executable,PYTHON) or Path(sys.prefix).resolve()!=PYTHON.parent.parent.resolve():
        raise RuntimeError('wrong qualified Python/venv location')
    raw=sys.stdin.buffer.read(CAP+1)
    state['stdin_bytes']=len(raw)
    if len(raw)>CAP: raise RuntimeError('payload exceeds 256 KiB')
    payload=json.loads(raw)
    if payload.get('schema')!='ndu.scalar-envelope.seam-rog-payload.v1' or payload.get('root')!=str(ROOT):
        raise RuntimeError('wrong payload/root')
    if len(payload['files'])!=10: raise RuntimeError('ten deployment files required')
    ROOT.mkdir(mode=0o700,parents=False,exist_ok=False)
    state['root_created']=True
    state['runtime_before']['python']=identity(PYTHON.resolve(),64*1024*1024)
    seen=set()
    for item in payload['files']:
        rel=Path(item['path'])
        if not rel.parts or str(rel)!=item['path'] or rel.is_absolute() or '..' in rel.parts or str(rel) in seen:
            raise RuntimeError('unsafe/duplicate deployment path')
        seen.add(str(rel))
        body=item['content_utf8'].encode('utf-8')
        if len(body)!=item['bytes'] or hashlib.sha256(body).hexdigest()!=item['sha256']:
            raise RuntimeError('payload member identity mismatch')
        if rel.suffix=='.py':
            ast.parse(body.decode('utf-8'),filename=str(rel)); state['ast_files']+=1
        path=ROOT/rel; path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        state['deployment_attempts']+=1
        write_new(path,body,readonly=True)
    manifest=json.loads((ROOT/'SOURCE_FREEZE.json').read_text())
    if hashlib.sha256((ROOT/'SOURCE_FREEZE.json').read_bytes()).hexdigest()!=payload['source_freeze_sha256']:
        raise RuntimeError('deployed source freeze mismatch')
    input_raw=(ROOT/'INPUT_FREEZE.json').read_bytes()
    if hashlib.sha256(input_raw).hexdigest()!=payload['input_freeze_sha256']:
        raise RuntimeError('deployed input freeze mismatch')
    inputs=json.loads(input_raw)
    if seen!=({x['path'] for x in manifest['files']}|{'SOURCE_FREEZE.json'}|{x['path'] for x in inputs['files']}):
        raise RuntimeError('deployed inventory differs from source/input freeze')
    expected={item['path']:item for item in payload['files']}
    for rel in state['created_files']:
        observed=identity(ROOT/rel,CAP)
        if any(observed[key]!=expected[rel][key] for key in ('bytes','sha256')):
            raise RuntimeError('deployment readback identity mismatch: '+rel)
        state['deployment_before'].append({'path':rel,**observed})
    for name in ('source/scalar_seam','source','inputs'): os.chmod(ROOT/name,0o555)
    if any(n=='scalar_seam' or n.startswith('scalar_seam.') for n in sys.modules):
        raise RuntimeError('unexpected preloaded candidate namespace')
    sys.path.insert(0,str(ROOT/'source'))
    importlib.invalidate_caches()
    sys.argv=['scalar_seam.run','--source-freeze-sha256',payload['source_freeze_sha256'],
              '--input-freeze-sha256',payload['input_freeze_sha256'],'--output-dir',str(ROOT/'output')]
    state['runpy_attempts']+=1
    try:
        runpy.run_module('scalar_seam.run',run_name='__main__',alter_sys=True)
        raise RuntimeError('candidate returned without its declared SystemExit')
    except SystemExit as exc:
        code=0 if exc.code is None else exc.code
        if not isinstance(code,int): raise RuntimeError('noninteger candidate exit')
        state['candidate_exit_code']=code
        if code!=0: raise RuntimeError('candidate exit '+str(code))
except BaseException as exc:
    error('deploy_or_entry',exc)
finally:
    for rel in state['created_files']:
        try: state['deployment_after'].append({'path':rel,**identity(ROOT/rel,CAP)})
        except BaseException as exc: error('source_after:'+rel,exc)
    if state['runpy_attempts'] and state['deployment_after']!=state['deployment_before']:
        error('source_join',RuntimeError('source identity changed'))
    try:
        state['runtime_after']['python']=identity(PYTHON.resolve(),64*1024*1024)
        if state['runtime_before'] and state['runtime_after']!=state['runtime_before']:
            raise RuntimeError('runtime file identity changed')
    except BaseException as exc: error('runtime_after',exc)
    try:
        output=ROOT/'output'
        if state['root_created'] and output.exists():
            for path in sorted(output.iterdir()):
                state['output_index'].append({'path':str(path.relative_to(ROOT)),**identity(path,8*1024*1024)})
        if state['candidate_exit_code']==0:
            if {r['path'] for r in state['output_index']}!={'output/PLAN.json','output/TRACE.jsonl','output/RESULT.json'}:
                raise RuntimeError('unexpected success artifact inventory')
            result=json.loads((output/'RESULT.json').read_text())
            state['candidate_counts']=result.get('counts')
            if not result.get('complete') or not result.get('all_passed') or result.get('counts')!=manifest['expected_event_counts']:
                raise RuntimeError('candidate postcondition failed')
            if len(result.get('checks',[]))!=manifest['expected_checks']:
                raise RuntimeError('candidate check count mismatch')
            if result.get('original_qualification_all_passed') is not False or result.get('supplement_only') is not True:
                raise RuntimeError('original failure must remain separately labelled')
    except BaseException as exc: error('artifact_index_or_postcondition',exc)
state['elapsed_seconds']=time.monotonic()-started
state['complete']=(state['candidate_exit_code']==0 and state['first_error'] is None and not state['cleanup_errors'])
state['scope']='At most one runpy attempt; actual scientific counts come from the candidate result. No child/warmup/install.'
raw=(json.dumps(state,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
try:
    if not state['root_created']: raise RuntimeError('no new owned root for launcher result')
    if len(raw)>262144: raise RuntimeError('launcher result cap')
    write_new(ROOT/'LAUNCH_RESULT.json',raw)
    print(json.dumps({'launcher_complete':state['complete'],'first_error':state['first_error'],
          'result':{'path':str(ROOT/'LAUNCH_RESULT.json'),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}}),flush=True)
except BaseException as exc:
    state['complete']=False
    error('launcher_result_write',exc)
    print(json.dumps({'launcher_complete':False,'failure_prefix':state}),flush=True)
raise SystemExit(0 if state['complete'] else 1)

"""Resume the observed pre-gate failure without replaying patches or Git baseline."""
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import sys
import time
import traceback

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-agentd-four-gate-source-29c21622-v1')
SOURCE = ROOT / 'source'
PACKAGE = ROOT / 'research_overlay_package'
OLD = ROOT / 'build_actual_v1'
OUTPUT = ROOT / 'build_actual_v1r1'
SUPERVISOR = ROOT / 'build_supervisor_v1'
HEAD = '1237051b9a950f6e8a576edd0721edf832d3356d'
OLD_RESULT = '160f4c7ffa28657a0d4ff15d38ef3b30aa3a18349ec83c621cae9dbe8328d901'
GIB = 1024**3

def need(ok, message):
    if not ok:
        raise ValueError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def read_pin(path, size, sha):
    need(path.stat().st_size == size, 'metadata size: '+str(path))
    raw = path.read_bytes()
    need(len(raw) == size and digest(raw) == sha, 'metadata SHA: '+str(path))
    return raw

read_pin(SUPERVISOR/'run_build.py', 20435, '19ad151d284bd608861b7c42565ef864d99f3ad888c34982b2068c238de79124')
read_pin(SUPERVISOR/'run_command.py', 8189, 'e9cfbdeede2b59561d68bba8c498940c588caa374fd7e431f3773bf859fad9a0')
sys.path.insert(0, str(SUPERVISOR))
from run_command import file_pin, run_command, save, sync_dir
from run_build import GATES, source_pin, safe_path, stable

def raw_save(path, raw):
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    sync_dir(path.parent)

def exact_candidate_before_mode(path, row):
    before = os.lstat(path)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_uid == os.geteuid(), 'owned single regular candidate')
    need(stat.S_IMODE(before.st_mode) in (0o600, 0o644), 'only declared non-executable source modes')
    with os.fdopen(os.open(path, os.O_RDONLY|os.O_NOFOLLOW), 'rb') as f:
        need(stable(os.fstat(f.fileno())) == stable(before), 'candidate open stable')
        raw = f.read(row['bytes']+1)
        need(stable(os.fstat(f.fileno())) == stable(before), 'candidate read stable')
    need(stable(os.lstat(path)) == stable(before), 'candidate pathname stable')
    need(len(raw) == row['bytes'] and digest(raw) == row['sha256'], 'candidate bytes unchanged')
    need(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == row['git_blob'],
         'candidate Git blob unchanged')
    return before

def main():
    resource.setrlimit(resource.RLIMIT_AS, (32*GIB,32*GIB))
    resource.setrlimit(resource.RLIMIT_CPU, (33000,34500))
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    signal.alarm(35500)
    os.umask(0o022)
    need(ROOT.resolve() == ROOT and not any(p.is_symlink() for p in (ROOT,*ROOT.parents)),
         'owned fixed root without symlink parents')
    OUTPUT.mkdir(mode=0o700)
    sync_dir(OUTPUT.parent)
    result = {'schema':'ndu.agentd.pre-gate-mode-resume.v1','passed':False,'error':None,
              'previous_actual_result_sha256':OLD_RESULT,'derived_git_head':HEAD,
              'patches_reapplied':False,'Git_baseline_recreated':False,
              'CODEX_SANDBOX_environment_unchanged':True,'commands':[],'gates':[],
              'publication_ready':False}
    started = time.monotonic()
    environment = dict(os.environ)
    delta = {'CARGO_BUILD_JOBS':'2','RUSTUP_TOOLCHAIN':'1.96.0-x86_64-unknown-linux-gnu'}
    environment.update(delta)
    git_environment = dict(environment)
    git_delta = {**delta,'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_SYSTEM':'/dev/null',
                 'GIT_CONFIG_GLOBAL':'/dev/null','GIT_ATTR_NOSYSTEM':'1'}
    git_environment.update(git_delta)
    tools = {}
    resolved = {}
    git = None
    target_names = set()
    for name, suffix, wall in GATES:
        result['gates'].append({'name':name,'argv_suffix':suffix,'wall_seconds':wall,
                                'status':'NOT_RUN','result':None})
    def command(label, argv, wall=60, cpu=45, memory=2*GIB, git_command=False, gate=None):
        folder = OUTPUT/(str(len(result['commands'])).zfill(3)+'_'+label)
        if gate is not None:
            gate.update(status='STARTING',directory=folder.name)
        reply = run_command(folder, argv, SOURCE/'codex-rs',
                            git_environment if git_command else environment,
                            git_delta if git_command else delta,
                            wall=wall,cpu=cpu,address_space=memory,
                            log_limit=(256 if gate is not None else 16)*1024**2)
        result['commands'].append({'directory':folder.name,'result':reply})
        if gate is not None:
            gate.update(status='PASS' if reply['passed'] else 'FAIL',result=reply)
        print(json.dumps({'command':label,'passed':reply['passed'],
                          'exit_code':reply['exit_code'],'saved':str(folder)}),flush=True)
        need(reply['passed'],'command failed: '+label)
        return (folder/'stdout.original.bin').read_bytes()
    def g(label,*args):
        return command(label,[git,'-c','core.hooksPath='+str(OLD/'empty_template'),
               '-c','core.autocrlf=false','-c','core.filemode=true','-c','core.symlinks=true',
               '-c','core.fsmonitor=false','-c','core.attributesFile=/dev/null',
               '-c','commit.gpgsign=false','-c','gc.auto=0','-C',str(SOURCE),*args],
               wall=120,cpu=90,git_command=True)
    try:
        old_raw = read_pin(OLD/'RESULT.json',41383,OLD_RESULT)
        raw_save(OUTPUT/'PREVIOUS_RESULT.original.json',old_raw)
        old = json.loads(old_raw)
        need(old['passed'] is False and old['error']['message']=='unsupported source mode'
             and old['derived_git_head']==HEAD, 'exact observed pre-gate failure')
        need(len(old['commands'])==30 and all(c['result']['passed'] for c in old['commands']),
             'all prior setup commands actually passed')
        need(all(gate['status']=='NOT_RUN_AFTER_FAILURE' and gate['result'] is None
                 for gate in old['gates']), 'no prior formatter/test gate execution')
        need([(x['name'],x['argv_suffix'],x['wall_seconds']) for x in old['gates']]==GATES,
             'identical six original gates')
        forbidden=('GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE','GIT_COMMON_DIR','GIT_NAMESPACE',
                   'GIT_OBJECT_DIRECTORY','GIT_ALTERNATE_OBJECT_DIRECTORIES',
                   'GIT_CONFIG','GIT_CONFIG_PARAMETERS','GIT_CONFIG_COUNT')
        need(not any(k in environment for k in forbidden),'no inherited Git routing')
        mf_raw=read_pin(PACKAGE/'PACKAGE_MANIFEST.json',23888,
                       'e1e932946ea71a12395788136c38414d46f76e67f0784506cde031d00b9124f3')
        mf=json.loads(mf_raw)
        for row in mf['files']:
            read_pin(safe_path(PACKAGE,row['path']),row['bytes'],row['sha256'])
        for name,size,sha in [
            ('TOOLS.observed.json',1962,'cce99e7a26e9f3fcbfbf5d0461396543828ca19cfa1557cff10afdeb2c060531'),
            ('TOOLCHAIN_BINARIES.observed.json',865,'4186e04b725598d9636294060d4003f115660caf7b4b3351e8168ee736bea398'),
            ('DERIVED_BASELINE.json',258,'1c016265f8716a37cee29c8926a8abbb673f76df362c4c9b705424266edfd5fc')]:
            raw_save(OUTPUT/name,read_pin(OLD/name,size,sha))
        tools=json.loads((OUTPUT/'TOOLS.observed.json').read_bytes())
        resolved=json.loads((OUTPUT/'TOOLCHAIN_BINARIES.observed.json').read_bytes())
        git=tools['git']['launch_path']
        def check_tools():
            for name,pin in tools.items():
                need(os.path.abspath(shutil.which(name) or '')==pin['launch_path'],'same PATH tool')
                need(file_pin(Path(pin['launch_path']).resolve())==pin['binary'],'same tool bytes')
            for pin in resolved.values():
                need(file_pin(pin['path'])==pin,'same pinned toolchain bytes')
        check_tools()
        need(g('existing_derived_head','rev-parse','HEAD').decode().strip()==HEAD,'same actual derived baseline')
        need(g('existing_remotes','remote').strip()==b'','derived validation has no remote')
        final=json.loads((PACKAGE/'FINAL_RESEARCH_TARGETS.json').read_bytes())['files']
        target_names={r['path'] for r in final}
        need(len(target_names)==13,'fixed thirteen lifecycle paths')
        mode_rows=[]
        for row in final:
            path=safe_path(SOURCE,row['path'])
            before=exact_candidate_before_mode(path,row)
            mode_rows.append({'path':row['path'],'before_mode':stat.S_IMODE(before.st_mode),
                              'expected_mode':0o644,'before_stat':list(stable(before)),**row})
        save(OUTPUT/'MODE_PREFLIGHT.json',{'files':mode_rows,'all_original_bytes_exact':True})
        changes=[]
        for row in final:
            path=safe_path(SOURCE,row['path'])
            before=exact_candidate_before_mode(path,row)
            if stat.S_IMODE(before.st_mode)==0o600:
                fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
                try:
                    need(stable(os.fstat(fd))==stable(before),'mode repair stable descriptor')
                    os.fchmod(fd,0o644);os.fsync(fd)
                finally:
                    os.close(fd)
                sync_dir(path.parent)
                changes.append(row['path'])
            pin=source_pin(path)
            need(all(pin[k]==row[k] for k in ('bytes','sha256','git_blob')) and pin['mode']=='100644',
                 'unchanged candidate content with declared Git mode')
        save(OUTPUT/'MODE_REPAIR.json',{'passed':True,'changed':changes,'contents_modified':False,
                                      'expected_mode':'100644','future_source_umask':'022'})
        closure=json.loads((PACKAGE/'RESEARCH_GATE_CLOSURE.json').read_bytes())['files']
        expected={r['path']:{'mode':r['mode'],'bytes':r['size'],'git_blob':r['sha']} for r in closure}
        for row in final:
            expected[row['path']]={'mode':'100644',**{k:row[k] for k in ('bytes','git_blob')}}
        observed=[]
        for name,pin in sorted(expected.items()):
            actual=source_pin(safe_path(SOURCE,name))
            need(all(actual[k]==v for k,v in pin.items()),'entire current source unchanged: '+name)
            observed.append({'path':name,**actual})
        actual_names=set()
        for folder,dirs,files in os.walk(SOURCE,followlinks=False):
            if Path(folder)==SOURCE:
                dirs[:]=[d for d in dirs if d not in ('.git','_SOURCE_RECONSTRUCTION')]
            for name in list(dirs):
                p=Path(folder)/name
                if p.is_symlink():
                    actual_names.add(p.relative_to(SOURCE).as_posix());dirs.remove(name)
            actual_names.update((Path(folder)/name).relative_to(SOURCE).as_posix() for name in files)
        need(actual_names==set(expected),'no unplanned source paths before first gate')
        save(OUTPUT/'RESUMED_SOURCE_VERIFIED.json',{'passed':True,'files':observed})
        g('stage_declared_candidate','add','--',*sorted(target_names))
        changed=g('prefmt_changed_paths','diff','--name-only','-z','HEAD')
        need({os.fsdecode(p) for p in changed.split(b'\0') if p}==target_names,'exact formatter scope')
        for gate,(_,suffix,wall) in zip(result['gates'],GATES):
            check_tools()
            originals=[]
            for name in sorted(target_names):
                pin=source_pin(SOURCE/name);raw=(SOURCE/name).read_bytes()
                need(digest(raw)==pin['sha256'] and source_pin(SOURCE/name)==pin,'stable gate source')
                originals.append({'path':name,**pin,'content_base64':base64.b64encode(raw).decode()})
            path=OUTPUT/(gate['name']+'_INPUT_SOURCE.original.json')
            save(path,{'scope':'all 13 lifecycle paths immediately before this gate','files':originals})
            gate['input_source']=file_pin(path)
            command(gate['name'],[tools['just']['launch_path'],*suffix],wall=wall,
                    cpu=wall,memory=16*GIB,gate=gate)
        result['passed']=all(gate['status']=='PASS' for gate in result['gates'])
    except BaseException as exc:
        result['passed']=False
        result['error']={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        for gate in result['gates']:
            if gate['status'] in ('NOT_RUN','STARTING'):
                gate['status']='NOT_RUN_AFTER_FAILURE' if gate['status']=='NOT_RUN' else 'FAIL'
    finally:
        if git is not None:
            try:
                diff=g('final_publication_diff','diff','--binary','--full-index','--no-ext-diff','HEAD','--')
                raw_save(OUTPUT/'FINAL_AGAINST_FIXED_RESEARCH.patch',diff)
                g('final_numstat','diff','--numstat','HEAD','--')
                g('final_status','status','--porcelain=v1','-z','--untracked-files=all')
                paths=g('final_changed_paths','diff','--name-only','-z','HEAD','--')
                result['final_changed_paths']=[os.fsdecode(p) for p in paths.split(b'\0') if p]
                result['publication_patch']=file_pin(OUTPUT/'FINAL_AGAINST_FIXED_RESEARCH.patch')
            except BaseException as exc:
                result['passed']=False
                result['final_capture_error']={'type':type(exc).__name__,'message':str(exc)}
        result['wall_seconds_hex']=(time.monotonic()-started).hex()
        save(OUTPUT/'RESULT.json',result)
    print(json.dumps({'passed':result['passed'],'output':str(OUTPUT),'error':result['error']}),flush=True)
    return 0 if result['passed'] else 1

if __name__=='__main__':
    sys.exit(main())


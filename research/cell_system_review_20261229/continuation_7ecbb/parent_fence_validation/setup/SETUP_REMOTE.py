"""Create a new sparse c8ed checkout, retaining every setup result."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import traceback

ROOT = Path('/var/tmp/hepta-parent-fence-7ecbb-v1')
REPO = ROOT / 'repo'
OUT = ROOT / 'setup-v1'
CACHE = Path('/var/tmp/hepta-temporal-feedback-sharp-7ecbb-v1/repo/.git/objects')
BASE = 'c8ed4b55da43c9161be5411b0a8474c326533a9f'
ROOT.mkdir(exist_ok=False)
OUT.mkdir(exist_ok=False)
state = {'schema':'hepta.parent-fence.setup.v1','baseline':BASE,'commands':[],
         'source_objects_readonly':str(CACHE),'network_fetches':0,
         'rust_tests_run':0,'status':'preparing'}
started = time.monotonic()
environment = os.environ.copy()
environment['GIT_TERMINAL_PROMPT'] = '0'

def identity(path):
    b=path.read_bytes()
    return {'path':str(path),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def run(name,argv,cwd=None,check=True):
    so=OUT/(f"{len(state['commands']):02d}_{name}.stdout.log")
    se=OUT/(f"{len(state['commands']):02d}_{name}.stderr.log")
    begin=time.monotonic()
    with so.open('xb') as stdout,se.open('xb') as stderr:
        p=subprocess.Popen(argv,cwd=cwd or REPO,env=environment,stdout=stdout,stderr=stderr)
        _,status,usage=os.wait4(p.pid,0);p.returncode=os.waitstatus_to_exitcode(status)
    record={'phase':name,'argv':argv,'cwd':str(cwd or REPO),'exit_code':p.returncode,
            'wall_seconds':time.monotonic()-begin,'stdout':identity(so),'stderr':identity(se),
            'resources':{'scope':'Linux wait4 for command and waited-for descendants',
                         'user_cpu_seconds':usage.ru_utime,'system_cpu_seconds':usage.ru_stime,
                         'peak_rss_kib':usage.ru_maxrss}}
    state['commands'].append(record)
    print(json.dumps(record),flush=True)
    if check and p.returncode:raise RuntimeError(name+' failed; original output retained')
    return p.returncode,so.read_text(errors='replace')

code=1
try:
    (OUT/'SETUP_REMOTE.py').write_bytes(Path(__file__).read_bytes())
    assert CACHE.is_dir() and not CACHE.is_symlink()
    run('init',['git','init',str(REPO)],ROOT)
    with (REPO/'.git/objects/info/alternates').open('x') as f:f.write(str(CACHE)+'\n')
    run('sparse',['git','sparse-checkout','set','--cone','codex-rs','scripts','.cargo','.github','third_party'])
    result,_=run('cached_commit',['git','cat-file','-e',BASE+'^{commit}'],check=False)
    state['cached_commit_available']=result==0
    if result:
        run('origin',['git','remote','add','origin','https://github.com/TrillionniumFoundation/hepta-private-ci.git'])
        run('promisor',['git','config','--local','remote.origin.promisor','true'])
        run('filter',['git','config','--local','remote.origin.partialclonefilter','blob:none'])
        state['network_fetches']+=1
        run('fetch',['git','-c','http.version=HTTP/1.1','-c','http.lowSpeedLimit=1000',
                     '-c','http.lowSpeedTime=60','fetch','--no-tags','--depth=1',
                     '--filter=blob:none','origin',BASE])
    run('checkout',['git','-c','http.version=HTTP/1.1','-c','http.lowSpeedLimit=1000',
                    '-c','http.lowSpeedTime=60','checkout','--detach',BASE])
    _,head=run('head',['git','rev-parse','HEAD']);assert head.strip()==BASE
    _,clean=run('clean',['git','status','--porcelain=v1','--untracked-files=all']);assert not clean.strip()
    state['agents']=identity(REPO/'AGENTS.md')
    assert state['agents']['sha256']=='c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480'
    state['free_disk_bytes']=shutil.disk_usage(ROOT).free
    assert state['free_disk_bytes']>2*1024*1024*1024
    state['status']='clean_fixed_checkout_ready'
    code=0
except BaseException as error:
    state['status']='failed';state['error']=f'{type(error).__name__}: {error}'
    (OUT/'FAILURE.txt').write_text(traceback.format_exc())
finally:
    state['wall_seconds']=time.monotonic()-started
    (OUT/'RESULT.json').write_text(json.dumps(state,indent=2)+'\n')
    print(json.dumps(state),flush=True)
sys.exit(code)

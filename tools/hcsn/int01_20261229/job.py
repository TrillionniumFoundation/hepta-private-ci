"""Offline qualification of fixed public test crates in a new temporary directory."""
import base64
import bz2
import collections
import contextlib
from hashlib import sha1,sha256
import io
import json
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess
import tempfile
import time


def ensure(ok,why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return sha256(b).hexdigest()


def blob_id(b):
    return sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()


def index_id(entries):
    return sha(json.dumps(entries,sort_keys=True,separators=(',',':')).encode())


def checked_index(work,expected):
    actual={}
    for name in ['hepta-types','hepta-neuron','hepta-infer-core']:
        for f in (work/name).rglob('*'):
            ensure(not f.is_symlink(),'unexpected link')
            if f.is_file():
                actual[f.relative_to(work).as_posix()]=blob_id(f.read_bytes())
    ensure(actual==expected,'input tree differs from provided content-addressed index')
    return index_id(actual)


def apply_delta(root,delta):
    env=dict(os.environ,GIT_CEILING_DIRECTORIES=str(root.parent))
    for name in ['GIT_DIR','GIT_INDEX_FILE','GIT_WORK_TREE']:
        env.pop(name,None)
    for mode in [['--check'],[]]:
        cmd=['git','apply',*mode,'--whitespace=error','-p2','-']
        proc=subprocess.run(cmd,cwd=root,env=env,input=delta,capture_output=True,timeout=15)
        ensure(proc.returncode==0,proc.stderr.decode(errors='replace')[-600:])


def resources(base):
    gib=1<<30
    disk=shutil.disk_usage(base).free
    host=next(int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines()
              if line.startswith('MemAvailable:'))
    cgroup=Path('/sys/fs/cgroup')
    limits=[host]
    if (cgroup/'memory.max').is_file():
        cap=(cgroup/'memory.max').read_text().strip()
        if cap!='max':
            limits.append(int(cap)-int((cgroup/'memory.current').read_text()))
    ensure(disk>=gib and min(limits)>=2*gib,'insufficient resources')


def run_isolated(base,manifest,delta,roots,provided):
    # materialize is the pinned repository helper. It accepts exact Git blob IDs only.
    ensure(sha(delta)==manifest['patch_sha256'],'patch pin')
    final=dict(base)
    final.update({k:v['tree'] for k,v in manifest['files'].items()})
    ensure(len(final)==manifest['tree_files'] and index_id(final)==manifest['index_sha256'],'tree index')
    os.umask(0o077)
    t=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='cell-typed-study-') as directory:
        work=Path(directory)
        resources(work)
        with contextlib.redirect_stdout(io.StringIO()):
            materialize(work,roots,base,provided)
        root_id=checked_index(work,base)
        apply_delta(work,delta)
        common=checked_index(work,final)
        ensure(common==manifest['index_sha256'],'installed tree')
        for name,check in manifest['files'].items():
            ensure(sha((work/name).read_bytes())==check['sha256'],'changed source digest')
        local=work/'scratch'
        local.mkdir()
        env=dict(os.environ,TMPDIR=str(local),CARGO_NET_OFFLINE='true',CARGO_TARGET_DIR=str(work/'target'),
                 CARGO_INCREMENTAL='0',CARGO_PROFILE_TEST_DEBUG='0',CARGO_PROFILE_DEV_DEBUG='0',
                 CARGO_BUILD_JOBS='1',RUST_TEST_THREADS='1',RAYON_NUM_THREADS='1',RUST_BACKTRACE='0')
        command=['cargo','test','-p','codex-hepta-neuron','--lib','--offline','-j','1','--','--test-threads=1']
        rust=subprocess.run(['rustc','--version'],cwd=work,env=env,capture_output=True,text=True,
                            timeout=20,check=True).stdout.strip()
        proc=subprocess.run(command,cwd=work,env=env,text=True,capture_output=True,timeout=440)
        out=proc.stdout
        log=proc.stderr
        if proc.returncode:
            text=('\n'.join((log[-3700:],out[-1650:]))).replace(str(work),'<trial>').replace(str(Path.home()),'<home>')
            raise RuntimeError(text)
        tests=re.findall(r'^test (.*?) \.\.\. (ok|ignored|FAILED)\b',out,re.M)
        summary=re.search(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',out)
        ensure(summary,'test conclusion')
        passed,failed,ignored,measured,filtered=map(int,summary.groups())
        ensure(passed==sum(x[1]=='ok' for x in tests) and not failed and not filtered,'test count')
        relevant=('cell_journal::tests::temporal::','cell_journal::tests::roles::',
                  'cell_journal::tests::kernel_compat::','cell_journal::tests::transition::',
                  'temporal_trace::','cell_next_snapshot::')
        focused=[name for name,status in tests if status=='ok' and name.startswith(relevant)]
        ensure(len(focused)>=20 and any('mixed_reopen_preserves' in x for x in focused),'coverage')
        ensure(checked_index(work,final)==common,'source changed during tests')
        receipt=dict(status='ok',main=manifest['main'],robust=manifest['robust'],base_index=root_id,
                     tree_index=common,tree_count=len(final),patch=sha(delta),command=command,
                     rust=rust,source_manifest=sha((work/'Cargo.toml').read_bytes()),
                     lock=sha((work/'Cargo.lock').read_bytes()),passed=passed,failed=failed,ignored=ignored,
                     filtered=filtered,measured=measured,all_names_sha256=index_id(sorted(tests)),
                     counts=dict(sorted(collections.Counter(k.split('::')[0] for k,v in tests if v=='ok').items())),
                     skip_names=sorted(k for k,v in tests if v=='ignored'),new_and_related=sorted(focused),
                     elapsed_seconds=round(time.monotonic()-t,3),
                     child_max_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                     warnings=len(re.findall(r'^warning:',log,re.M)),
                     production=False,activation=False,workspace_tests=False)
    ensure(not work.exists(),'cleanup')
    receipt['temporary_tree_removed']=True
    return receipt


def invoke(base,manifest,delta,roots,provided):
    row=run_isolated(base,manifest,delta,roots,provided)
    print('RESULT',json.dumps(row,separators=(',',':'),sort_keys=True),flush=True)

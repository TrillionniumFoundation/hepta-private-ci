"""Offline build and tests. Injected after the pinned three-crate helper."""
import base64
import bz2
import contextlib
import io
import json
import re
import resource
import shutil
import sys
import time

PREFIX='cell_journal::tests::temporal::v2::learner::'
CASES=['causal_credit_arms_and_observed_zero_feedback',
       'cold_selector_recovery_and_terminal_withdrawal',
       'reject_pending_stale_history_and_every_payload_byte',
       'two_roles_two_successions_exact_states_and_reversible_selection']


def dispatch(base,tree,delta,attached,roots,suite):
    os.umask(0o077)
    user=Path.home()
    start=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='q61-offline-') as directory:
        work=Path(directory)
        ensure(shutil.disk_usage(work).free>(1<<30),'insufficient space')
        with contextlib.redirect_stdout(io.StringIO()):
            materialize(work,roots,base,attached)
        ensure(checked_index(work,base)==tree['before'],'source')
        ensure(sha(delta)==tree['patch_sha256'],'patch')
        apply_delta(work,delta)
        updated={**base,**{k:v['tree'] for k,v in tree['files'].items()}}
        ensure(checked_index(work,updated)==tree['index_sha256'],'final source')
        for k,v in tree['files'].items():
            ensure(sha((work/k).read_bytes())==v['sha256'],k)
        home=work/'home'
        temp=work/'scratch'
        home.mkdir()
        temp.mkdir()
        common=dict(PATH=str(user/'.cargo/bin')+os.pathsep+os.environ['PATH'],
                    HOME=str(home),TMPDIR=str(temp),TMP=str(temp),TEMP=str(temp),
                    LANG='C',CARGO_BUILD_JOBS='1',RAYON_NUM_THREADS='1',
                    RUST_TEST_THREADS='1',RUST_BACKTRACE='0')
        env=dict(common,CARGO_HOME=os.environ.get('CARGO_HOME',str(user/'.cargo')),
                 RUSTUP_HOME=os.environ.get('RUSTUP_HOME',str(user/'.rustup')),
                 CARGO_NET_OFFLINE='true',CARGO_TARGET_DIR=str(work/'target'),
                 CARGO_INCREMENTAL='0',CARGO_PROFILE_TEST_DEBUG='0',CARGO_PROFILE_DEV_DEBUG='0')
        def run(args,build=False,timeout=120):
            p=subprocess.run(args,cwd=work if build else work/'hepta-neuron',
                             text=True,env=env if build else common,capture_output=True,timeout=timeout)
            out=p.stdout
            if p.returncode:
                text=p.stderr[-8000:]+'\n'+out[-3600:]
                raise RuntimeError(text.replace(str(work),'<trial>').replace(str(user),'<home>'))
            return out,p.stderr
        version=run(['rustc','--version'],True)[0].strip()
        cmd=['cargo','test','-p','codex-hepta-neuron','--lib','--offline','-j','1','--no-run']
        begin=time.monotonic()
        _,log=run(cmd,True,400)
        built=round(time.monotonic()-begin,3)
        binaries=[p for p in (work/'target/debug/deps').glob('codex_hepta_neuron-*')
                  if p.is_file() and not p.suffix and os.access(p,os.X_OK)]
        ensure(len(binaries)==1,'one binary')
        binary=binaries[0]
        listing=run([str(binary),'--list','--format','terse'])[0]
        names=sorted(re.findall(r'^(.+): test$',listing,re.M))
        focus=[x for x in names if x.startswith(PREFIX)]
        ensure(len(names)==len(set(names))==351 and focus==[PREFIX+x for x in sorted(CASES)],'case inventory')
        runlines={}
        for name in focus:
            output,err=run([str(binary),'--exact',name,'--test-threads=1','--nocapture'])
            ensure('test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 350 filtered out' in output,
                   'exact execution')
            runlines[name]=re.findall(r'Q61-(?:TRACE|COLD|ARM|RESTORED) [A-Za-z0-9 _-]+',output)
            ensure(not err.strip(),'unexpected test stderr')
        entire=False
        if suite:
            output,_=run([str(binary),'--test-threads=1'],timeout=440)
            ensure('test result: ok. 351 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out' in output,
                   'full suite')
            entire=True
        ensure(checked_index(work,updated)==tree['index_sha256'],'source after tests')
        result=dict(tree=tree['index_sha256'],source=tree['before'],revision=tree['main'],
                    patch=sha(delta),manifest=sha((work/'Cargo.toml').read_bytes()),
                    lock=sha((work/'Cargo.lock').read_bytes()),rust=version,build_command=cmd,
                    build_seconds=built,warnings=len(re.findall(r'^warning:',log,re.M)),
                    listed=len(names),names_sha256=index_id(names),exact_cases=runlines,
                    all_library_tests=entire,authority=False,deployment=False,production=False,
                    elapsed_seconds=round(time.monotonic()-start,3),
                    max_child_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    ensure(not work.exists(),'scratch cleanup')
    result['cleanup']=True
    print(json.dumps(result,sort_keys=True,indent=2))


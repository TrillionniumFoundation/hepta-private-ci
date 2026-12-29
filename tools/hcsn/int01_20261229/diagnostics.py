"""Observe the original Rust test harness, then independently replay the slowest or failed case."""
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess
import tempfile
import time

MIB=1<<20


def media(directory):
    mounts=[]
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        left,right=line.split(' - ',1)
        point=Path(left.split()[4])
        if directory==point or point in directory.parents:
            mounts.append((len(point.parts),point,right.split()[0]))
    if not mounts:
        raise ValueError('mount lookup')
    return max(mounts,key=lambda item:item[0])[1:]


def require_disk():
    temp=Path('/tmp').resolve()
    if media(temp)[1] in ('tmpfs','ramfs','devtmpfs'):
        raise ValueError('ordinary disk build required')
    return str(temp)


def may_use_shm():
    shm=Path('/dev/shm')
    return (shm.is_dir() and not shm.is_symlink() and media(shm)==(shm,'tmpfs')
            and os.access(shm,os.W_OK|os.X_OK) and shutil.disk_usage(shm).free>=768*MIB)


def per_file_limit():
    old,cap=resource.getrlimit(resource.RLIMIT_FSIZE)
    here=128*MIB
    if old!=resource.RLIM_INFINITY:
        here=min(here,old)
    resource.setrlimit(resource.RLIMIT_FSIZE,(here,cap))


def allocated(base):
    total=0
    for path,names,files in os.walk(base):
        for name in files:
            try:
                total+=(Path(path)/name).lstat().st_blocks*512
            except FileNotFoundError:
                pass
    return total


PARENT='journal::tests::process_exit_without_destructors_releases_lock_and_keeps_committed_frame'
CHILD='journal::tests::child_process_commit_and_exit'
NESTED=re.compile(r'^(test '+re.escape(PARENT)+r' \.\.\. )[ \t]*\r?\n\s*running 1 test\s*\r?\n'
                  r'test '+re.escape(CHILD)+r' \.\.\. ',re.M)


def outer_harness(raw):
    # This one pinned journal test uses Command.status(), passes on stdout
    # and calls exit(0) in the child, bypassing the inner libtest's verdict.
    # The outer harness prints the parent verdict directly after that prefix.
    # Keep both outer tests, suppressing only this specific child preamble.
    return NESTED.subn(r'\1',raw)


def verify_coverage(listed,names,suite):
    if (len(set(listed))!=len(listed) or sorted(listed)!=sorted(names)
        or len(names)!=suite['started'] or suite['nested_count']!=1
        or not {PARENT,CHILD}.issubset(listed)):
        from collections import Counter
        raise ValueError(('outer harness mismatch',len(listed),len(names),suite,
                          (Counter(listed)-Counter(names)).most_common(8),
                          (Counter(names)-Counter(listed)).most_common(8)))


def monitor(binary,root,log,exact=None):
    args=[str(binary),'--test-threads=1','--color','never','--format','pretty']
    if exact:
        args+=['--exact',exact]
    start=last=time.monotonic()
    current=''
    active=''
    count=0
    elapsed={}
    peak=0
    slow=False
    reason=''
    use_shm=may_use_shm()
    home=root/'test-home'
    home.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='typed-cell-only-',dir='/dev/shm' if use_shm else root) as temp:
        child=dict(HOME=str(home),PATH=os.environ['PATH'],LANG='C',TMPDIR=temp,TMP=temp,TEMP=temp,
                   RAYON_NUM_THREADS='1',RUST_TEST_THREADS='1',RUST_BACKTRACE='0')
        with log.open('wb') as handle:
            process=subprocess.Popen(args,stdout=handle,stderr=handle,cwd=root/'hepta-neuron',
                                     env=child,preexec_fn=per_file_limit,start_new_session=True)
            try:
                while True:
                    ended=process.poll() is not None
                    now=time.monotonic()
                    peak=max(peak,allocated(temp))
                    whole=log.read_text(errors='replace')
                    raw,nested=outer_harness(whole)
                    names=re.findall(r'^test ([a-zA-Z0-9_:]+) \.\.\.',raw,re.M)
                    if names and names[-1]!=current:
                        if current:
                            elapsed[current]=round(now-last,3)
                        current=names[-1]
                        last=now
                        slow=False
                        if len(names)//25!=count//25 or not count:
                            print('PROGRESS',len(names),current,round(now-start,2),flush=True)
                        count=len(names)
                    if not slow and now-last>=3:
                        print('SLOW',count,current or exact or 'startup',round(now-last,2),flush=True)
                        slow=True
                    if ended:
                        if current:
                            elapsed[current]=round(now-last,3)
                        break
                    if peak>256*MIB or (use_shm and shutil.disk_usage(temp).free<512*MIB):
                        reason='capacity'
                    elif now-last>(125 if exact else 85) or now-start>420:
                        reason='timeout'
                    if reason:
                        print('STOP',reason,count,current or exact,flush=True)
                        break
                    time.sleep(.05)
            finally:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=15)
    slowest=max(elapsed,key=elapsed.get) if elapsed else ''
    if reason:
        slowest=current
    return raw,dict(nested_count=nested,returncode=process.returncode,stop=reason,elapsed=round(time.monotonic()-start,3),
                    started=count,slowest_observed=slowest,observed_seconds=elapsed.get(slowest,0),
                    sampled_peak_bytes=peak,tmpfs=use_shm,temporary_cases_removed=not Path(temp).exists())


def diagnose(work,env,command):
    old=Path.home()
    home=work/'build-home'
    home.mkdir()
    env.update(HOME=str(home),CARGO_HOME=env.get('CARGO_HOME',str(old/'.cargo')),
               RUSTUP_HOME=env.get('RUSTUP_HOME',str(old/'.rustup')))
    command[-2:]=['--no-run']
    def redact(s):
        return s.replace(str(work),'<trial>').replace(str(old),'<home>')
    print('BUILD',media(work)[1],'tmpfs_eligible',may_use_shm(),flush=True)
    begin=time.monotonic()
    compiled=subprocess.run(command,cwd=work,env=env,text=True,capture_output=True,timeout=300)
    if compiled.returncode:
        raise RuntimeError(redact(compiled.stderr[-5000:]))
    build_seconds=round(time.monotonic()-begin,3)
    choices=[p for p in (work/'target/debug/deps').glob('codex_hepta_neuron-*')
             if p.is_file() and not p.suffix and os.access(p,os.X_OK)]
    if len(choices)!=1:
        raise ValueError('expected exactly one libtest')
    binary=choices[0]
    listing=subprocess.run([str(binary),'--list','--format','terse'],cwd=work/'hepta-neuron',
                           env=env,text=True,capture_output=True,check=True,timeout=15).stdout
    listed=sorted(re.findall(r'^(.+): test$',listing,re.M))
    print('TESTS',len(listed),'build_seconds',build_seconds,flush=True)
    out,suite=monitor(binary,work,work/'suite.log')
    names=sorted(re.findall(r'^test (.*?) \.\.\. (?:ok|ignored|FAILED)\b',out,re.M))
    if not suite['returncode'] and not suite['stop']:
        verify_coverage(listed,names,suite)
    failures=re.findall(r'^test (.*?) \.\.\. FAILED\b',out,re.M)
    chosen=failures[0] if failures else suite['slowest_observed']
    if chosen not in listed or suite['stop']=='capacity':
        raise RuntimeError((suite,redact(out[-1000:])))
    print('EXACT',chosen,suite,flush=True)
    rerun,single=monitor(binary,work,work/'single.log',chosen)
    ok=bool(re.search(r'^test '+re.escape(chosen)+r' \.\.\. ok$',rerun,re.M))
    if (suite['returncode'] or suite['stop'] or failures or listed!=names or not ok
        or single['returncode'] or single['stop'] or single['started']!=1 or single['nested_count']!=int(chosen==PARENT)):
        raise RuntimeError((suite,failures,single,redact(out[-1700:]),redact(rerun[-800:])))
    return out,compiled.stderr,dict(nested_parent=PARENT,nested_child=CHILD,suite=suite,exact=single,exact_name=chosen,listed=len(listed),
                                    build_seconds=build_seconds,build_medium=media(work)[1],
                                    test_args=['--test-threads=1','--color','never','--format','pretty'],
                                    temporary_home=True,persistence_test=False,
                                    file_limit_mib=128,sampled_budget_mib=256,reserve_mib=512)

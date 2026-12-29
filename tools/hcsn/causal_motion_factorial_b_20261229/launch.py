"""Run only the requested frozen stage. Per-arm CPU and wall include separate process startup."""
from pathlib import Path
import hashlib,json,os,subprocess,sys,tempfile,time
ROOT=Path(__file__).resolve().parent
ORDER=('00','11','01','10')


def sha(b):return hashlib.sha256(b).hexdigest()


def run(cmd,art,arm,stage,replay):
    env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
    start=time.monotonic()
    with tempfile.TemporaryDirectory() as temp:
        env['TMPDIR']=temp
        proc=subprocess.Popen(cmd,env=env,cwd=temp,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        killed=False
        while True:
            pid,status,stats=os.wait4(proc.pid,os.WNOHANG)
            if pid:break
            if time.monotonic()-start>900 and not killed:
                os.kill(proc.pid,9)
                killed=True
            time.sleep(.025)
        proc.returncode=os.waitstatus_to_exitcode(status)
        news,err=proc.stdout.read(),proc.stderr.read()
        duration=time.monotonic()-start
    item=dict(arm=arm,exit=proc.returncode,timeout=killed,peak_rss_KiB=stats.ru_maxrss,
              elapsed=duration,cpu_user=stats.ru_utime,cpu_system=stats.ru_stime,
              stdout_sha256=sha(news),stderr_sha256=sha(err),operation=stage)
    if not replay:
        with (art/('timing_'+arm+'.json')).open('x') as f:json.dump(item,f,sort_keys=True,indent=2)
    print(news.decode()[-620:],item['exit'],round(duration,3),flush=True)
    if killed or proc.returncode or duration>900:
        print(err.decode()[-1400:],file=sys.stderr)
        raise ValueError('failed arm '+arm)


def execute(stage,args,replay):
    if stage not in ('build','evaluate') or len(args)!=(3 if stage=='build' else 5):raise ValueError('stage')
    paths=[Path(p).resolve() for p in args]
    art=paths[-1]
    art.mkdir(mode=0o700,exist_ok=replay)
    source='compile_one.py' if stage=='build' else 'evaluate_one.py'
    for arm in ORDER:
        cmd=[sys.executable,'-B',ROOT/source,arm,*paths]
        if replay:cmd.append('--check')
        run(cmd,art,arm,stage,replay)


if __name__=='__main__':
    replay=sys.argv[-1]=='--check'
    execute(sys.argv[1],sys.argv[2:-1] if replay else sys.argv[2:],replay)

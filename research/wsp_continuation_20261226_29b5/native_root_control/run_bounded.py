"""One owned child with fixed resource and source accounting."""
import argparse,hashlib,json,os,pathlib,resource,signal,subprocess,sys,time
def pin(p):
    b=pathlib.Path(p).read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);p.add_argument('--mode',choices=['ieee','native'],required=True);p.add_argument('command',nargs=argparse.REMAINDER);a=p.parse_args()
    if a.command and a.command[0]=='--':a.command=a.command[1:]
    assert a.command and pathlib.Path(a.command[0]).is_absolute()
    a.out.mkdir(parents=True,exist_ok=False);wall_limit=180 if a.mode=='ieee' else 300
    env=dict(os.environ);env['PYTHONDONTWRITEBYTECODE']='1';env['PYTHONPATH']='/tmp/root-cmov-current-verifier-v1/deps'
    freeze={'schema':'hepta.wsp.root-terminal-child-freeze.v1','mode':a.mode,'argv':a.command,'frozen_unix_ns':time.time_ns(),'CPU_limit_seconds':120,'wall_limit_seconds':wall_limit,'address_space_limit_bytes':536870912,'source':pin(__file__)}
    (a.out/'FREEZE.private.json').write_text(json.dumps(freeze,indent=2,sort_keys=True)+'\n')
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU,(120,121));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912));resource.setrlimit(resource.RLIMIT_FSIZE,(67108864,67108864));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.monotonic();killed=False
    with (a.out/'stdout.log').open('xb') as out,(a.out/'stderr.log').open('xb') as err:
        proc=subprocess.Popen(a.command,stdout=out,stderr=err,env=env,start_new_session=True,preexec_fn=limits)
        try:code=proc.wait(timeout=wall_limit)
        except subprocess.TimeoutExpired:
            killed=True;os.killpg(proc.pid,signal.SIGTERM)
            try:code=proc.wait(timeout=5)
            except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);code=proc.wait()
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    r={'schema':'hepta.wsp.root-terminal-child-cost.v1','mode':a.mode,'exit_code':code,'forced_owned_group_kill':killed,'CPU_user_seconds':after.ru_utime-before.ru_utime,'CPU_system_seconds':after.ru_stime-before.ru_stime,'CPU_total_seconds':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,'wall_seconds':time.monotonic()-start,'maximum_RSS_KiB':after.ru_maxrss,'freeze':pin(a.out/'FREEZE.private.json'),'stdout':pin(a.out/'stdout.log'),'stderr':pin(a.out/'stderr.log'),'scope':'Entire owned fresh child including imports and output; excludes wrapper and HIA service calls.'}
    (a.out/'PROCESS_COST.public.json').write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print(json.dumps(r));return 0 if code==0 and not killed else 1
if __name__=='__main__':sys.exit(main())

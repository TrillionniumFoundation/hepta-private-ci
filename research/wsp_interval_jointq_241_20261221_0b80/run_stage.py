"""Bounded sequential construction then evaluation; no retry."""
from pathlib import Path
import json,resource,subprocess,sys,time
from event_io import read,jb,pin

def main(root):
    root=Path(root).resolve();praw=read(root/'PROTOCOL_FROZEN.json');protocol=json.loads(praw)
    for name,identity in protocol['files'].items():read(root/name,identity)
    started=time.monotonic();before=resource.getrusage(resource.RUSAGE_CHILDREN)
    ledger=[];complete=False
    for module in ('construct.py','evaluate.py'):
        usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        spent=(usage.ru_utime+usage.ru_stime)-(before.ru_utime+before.ru_stime)
        remaining=int(900-spent);left=int(1200-(time.monotonic()-started))
        if remaining<1 or left<1:
            ledger.append(dict(module=module,not_started=True,reason='stage budget exhausted'))
            break
        def limits():
            resource.setrlimit(resource.RLIMIT_CPU,(remaining,remaining+1))
            resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
            resource.setrlimit(resource.RLIMIT_FSIZE,(512*1024**2,)*2)
        with (root/(module+'.stdout')).open('xb') as stdout,(root/(module+'.stderr')).open('xb') as stderr:
            try:
                r=subprocess.run([sys.executable,'-B',str(root/module),str(root)],cwd=root,
                    stdout=stdout,stderr=stderr,timeout=left,preexec_fn=limits,check=False)
                status=dict(module=module,exit_code=r.returncode)
            except BaseException as exc:
                status=dict(module=module,error=dict(type=type(exc).__name__,message=str(exc)))
        ledger.append(status)
        with (root/('RUN_LEDGER_'+str(len(ledger))+'.json')).open('xb') as f:f.write(jb(ledger))
        print(json.dumps(status),flush=True)
        if status.get('exit_code')!=0:break
    else:complete=True
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    total=(after.ru_utime+after.ru_stime)-(before.ru_utime+before.ru_stime)
    elapsed=time.monotonic()-started
    result=dict(completed=complete and total<=900 and elapsed<=1200,protocol=pin(praw),steps=ledger,
        child_CPU_seconds=total,wall_seconds=elapsed,
        no_rerun=True,no_new_worlds=True,no_actor_calls=True)
    with (root/'RUN_RECEIPT.json').open('xb') as f:f.write(jb(result))
    print(json.dumps(result),flush=True)
    return 0 if result['completed'] else 1

if __name__=='__main__':raise SystemExit(main(sys.argv[1]))

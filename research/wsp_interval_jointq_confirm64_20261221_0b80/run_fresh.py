"""Bounded four-phase single confirmation; no retry or new tape on failure."""
from pathlib import Path
import json,resource,subprocess,sys,time
from event_io import read,json_read,pin,jb,need

def main(root):
    root=Path(root).resolve();raw=read(root/'FRESH_PROTOCOL_FROZEN.json');protocol=json.loads(raw)
    for name,identity in protocol['files'].items():read(root/name,identity)
    start=time.monotonic();before=resource.getrusage(resource.RUSAGE_CHILDREN);ledger=[];complete=False
    for module in ('fresh_generate','fresh_actor','construct','evaluate'):
        now=resource.getrusage(resource.RUSAGE_CHILDREN);used=now.ru_utime+now.ru_stime-before.ru_utime-before.ru_stime
        remaining=int(900-used);left=int(1200-(time.monotonic()-start))
        if remaining<1 or left<1:
            ledger.append(dict(module=module,not_started=True,reason='exhausted stage budget'));break
        if module=='construct':
            b=json_read(root/'ACTOR_COMPLETION_BOUNDARY.json')
            read(root/'CANDIDATE_INPUT_MANIFEST.json',b['candidate_manifest'])
            read(root/'EVALUATION_INPUT_MANIFEST.json',b['evaluation_manifest'])
        def limits():
            resource.setrlimit(resource.RLIMIT_CPU,(remaining,remaining+1))
            resource.setrlimit(resource.RLIMIT_AS,(2147483648,)*2)
            resource.setrlimit(resource.RLIMIT_FSIZE,(536870912,)*2)
        with (root/(module+'.stdout')).open('xb') as out,(root/(module+'.stderr')).open('xb') as err:
            try:
                p=subprocess.run([sys.executable,'-B',str(root/'fresh_budget_entry.py'),module,str(root)],cwd=root,
                    stdout=out,stderr=err,timeout=left,preexec_fn=limits,check=False)
                status=dict(module=module,exit_code=p.returncode)
            except BaseException as exc:status=dict(module=module,error=dict(type=type(exc).__name__,message=str(exc)))
        ledger.append(status)
        with (root/('PHASE_LEDGER_'+str(len(ledger))+'.json')).open('xb') as f:f.write(jb(ledger))
        print(json.dumps(status),flush=True)
        if status.get('exit_code')!=0:break
    else:complete=True
    after=resource.getrusage(resource.RUSAGE_CHILDREN);cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    wall=time.monotonic()-start
    result=dict(completed=complete and cpu<=900 and wall<=1200,protocol=pin(raw),steps=ledger,child_CPU_seconds=cpu,wall_seconds=wall,no_retry=True)
    with (root/'RUN_RECEIPT.json').open('xb') as f:f.write(jb(result))
    print(json.dumps(result),flush=True);return 0 if result['completed'] else 1

if __name__=='__main__':raise SystemExit(main(sys.argv[1]))

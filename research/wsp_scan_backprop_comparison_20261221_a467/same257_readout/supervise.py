from pathlib import Path
import datetime,hashlib,json,resource,signal,subprocess,sys,time
root=Path(__file__).resolve().parent
source=root/'readout.py'
command=['/home/qian-qi/wsp_weightcode_scan_extended_20261221_a467/venv/bin/python','-I','-B','-u',str(source)]
start=time.monotonic()
record={'schema':'scan-once-readout-process-v1','source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'command':command,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'max_wall_seconds':360,'CPU_seconds_cap':300}
with (root/'PROCESS_START.json').open('x') as f:json.dump(record,f,indent=2,sort_keys=True)
print(json.dumps({'started':True,'source_sha256':record['source_sha256'],'at':record['started_utc']}),flush=True)
alarmed=False;forced=False
with (root/'stdout.log').open('xb') as out,(root/'stderr.log').open('xb') as err:
    child=subprocess.Popen(command,cwd=root,stdout=out,stderr=err)
    try:code=child.wait(timeout=340)
    except subprocess.TimeoutExpired:
        alarmed=True;child.send_signal(signal.SIGALRM)
        try:code=child.wait(timeout=max(1,360-(time.monotonic()-start)))
        except subprocess.TimeoutExpired:forced=True;child.kill();code=child.wait()
usage=resource.getrusage(resource.RUSAGE_CHILDREN)
record.update(returncode=code,wall_seconds=time.monotonic()-start,cpu_user_seconds=usage.ru_utime,cpu_system_seconds=usage.ru_stime,max_rss_kib=usage.ru_maxrss,graceful_budget_alarm=alarmed,forced_stop=forced,finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
with (root/'PROCESS_RECEIPT.json').open('x') as f:json.dump(record,f,indent=2,sort_keys=True)
print(json.dumps(record),flush=True)
sys.exit(0 if code==0 else 1)

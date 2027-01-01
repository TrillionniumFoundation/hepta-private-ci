"""Use the remaining original1200second CPU event budget; always retain receipts."""
from pathlib import Path
import datetime,hashlib,json,resource,signal,subprocess,sys,time

PREP=Path(__file__).resolve().parent
ROOT=Path('/home/agent/.cache/wsp-scan-bp-run-a467-v2')
ROOT.mkdir(mode=0o700,exist_ok=False)
source=PREP/'run_reduced_scan_bp_cpu.py'
raw=source.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='52bb8c8742010faf9a93cfa6db7339a97abc019f7165b564384760deeaa7de7b'
(ROOT/source.name).write_bytes(raw)
original_start=Path('/home/agent/.cache/wsp-scan-bp-run-a467-v1/wsp_scan_bp_work/evidence/PROTOCOL.json').stat().st_mtime
deadline=original_start+1200
started=time.monotonic();start_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()
remaining=deadline-time.time()
assert remaining>60, 'No useful remaining original event budget'
command=['/home/agent/.cache/wsp-scan-bp-venv-a467/bin/python','-u',str(ROOT/source.name)]
start_record={'schema':'scan-reduced-cpu-supervisor-v1','command':command,'cwd':str(ROOT),
              'source_sha256':hashlib.sha256(raw).hexdigest(),'started_utc':start_utc,
              'original_event_start_epoch':original_start,'hard_deadline_epoch':deadline,
              'remaining_original_wall_budget_seconds':remaining,'graceful_signal_reserve_seconds':20}
(ROOT/'START_RECEIPT.json').write_text(json.dumps(start_record,indent=2,sort_keys=True)+'\n')
sent_alarm=False;force_stopped=False
with (ROOT/'stdout.log').open('xb') as stdout,(ROOT/'stderr.log').open('xb') as stderr:
    process=subprocess.Popen(command,cwd=ROOT,stdout=stdout,stderr=stderr)
    try:
        returncode=process.wait(timeout=max(1,remaining-20))
    except subprocess.TimeoutExpired:
        sent_alarm=True
        process.send_signal(signal.SIGALRM)
        try:returncode=process.wait(timeout=max(1,deadline-time.time()))
        except subprocess.TimeoutExpired:
            force_stopped=True;process.kill();returncode=process.wait()
usage=resource.getrusage(resource.RUSAGE_CHILDREN)
result={**start_record,'returncode':returncode,'wall_seconds':time.monotonic()-started,
        'finished_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'original_event_total_wall_seconds':time.time()-original_start,
        'sent_graceful_budget_alarm':sent_alarm,'force_stopped':force_stopped,
        'cpu_user_seconds':usage.ru_utime,'cpu_system_seconds':usage.ru_stime,
        'max_rss_kib':usage.ru_maxrss,'all_streams_preserved':True}
(ROOT/'PROCESS_RECEIPT.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result),flush=True)
sys.exit(0 if returncode==0 else 1)

#!/usr/bin/env python3
from pathlib import Path
import datetime,hashlib,json,os,signal,subprocess,time
ROOT=Path('/home/qian-qi/work/chain-journal-diagnostic-ed6d')
EVIDENCE=Path('/home/qian-qi/work/chain-journal-diagnostic-ed6d-evidence')
SOURCE='b0e4002dcdc7274b67ccb2c98a410d47d1390f75'
TARGET=Path('/home/qian-qi/work/chain-journal-diagnostic-ed6d-target')
MAX_LIBRARY_INVOCATIONS=10
ARGV=['/home/qian-qi/.cargo/bin/cargo','test','--locked','-p','trnm-checkpoint-store','--lib']
env=os.environ.copy()
env['RUSTUP_TOOLCHAIN']='1.95.0'
env['CARGO_TARGET_DIR']=str(TARGET)
receipt={'source_commit':SOURCE,'argv':ARGV,'cwd':str(ROOT/'trillionnium'),'max_library_invocations':MAX_LIBRARY_INVOCATIONS,'max_test_processes_upper_bound':20,'budget_note':'One primary library test process plus at most one original child probe per invocation. No filtered single-test runs. Build helpers are not test processes.','parallelism':'Original default; no --test-threads override','stop_rule':'Stop on first nonzero exit, timeout, or JOURNAL_DIAGNOSTIC output; otherwise stop at the conservative 20-test-process upper bound.','runs':[]}
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def save():
 (EVIDENCE/'RUN_RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n')
save()
for i in range(1,MAX_LIBRARY_INVOCATIONS+1):
 started=now();begin=time.monotonic()
 process=subprocess.Popen(ARGV,cwd=ROOT/'trillionnium',env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True)
 timed_out=False
 try: raw=process.communicate(timeout=120)[0]
 except subprocess.TimeoutExpired:
  timed_out=True
  os.killpg(process.pid,signal.SIGTERM)
  try: raw=process.communicate(timeout=5)[0]
  except subprocess.TimeoutExpired:
   os.killpg(process.pid,signal.SIGKILL);raw=process.communicate(timeout=5)[0]
 path=EVIDENCE/('library-%02d.log'%i)
 path.write_bytes(raw)
 text=raw.decode('utf-8',errors='replace')
 item={'index':i,'start_utc':started,'end_utc':now(),'elapsed_wall_seconds':time.monotonic()-begin,'exit_code':process.returncode,'timed_out':timed_out,'log':path.name,'log_bytes':len(raw),'log_sha256':hashlib.sha256(raw).hexdigest(),'diagnostic_lines':[line for line in text.splitlines() if 'JOURNAL_DIAGNOSTIC' in line],'test_results':[line for line in text.splitlines() if line.startswith('test result:')]}
 receipt['runs'].append(item);save();print(json.dumps(item),flush=True)
 if process.returncode!=0 or timed_out or item['diagnostic_lines']:
  receipt['stop_reason']='diagnostic_captured' if item['diagnostic_lines'] else ('timeout' if timed_out else 'nonzero_exit_without_target_diagnostic')
  break
else:receipt['stop_reason']='bounded_budget_exhausted_without_reproduction'
receipt['completed_library_invocations']=len(receipt['runs'])
receipt['test_processes_upper_bound']=2*len(receipt['runs'])
receipt['end_utc']=now()
save()
print(json.dumps({'stop_reason':receipt['stop_reason'],'library_invocations':receipt['completed_library_invocations'],'test_processes_upper_bound':receipt['test_processes_upper_bound']}),flush=True)

import json, hashlib, shutil, subprocess, threading, datetime, time, os, resource
from pathlib import Path
import validate as v
import complete_inputs as q

candidate=json.loads((v.EV/'candidate-metadata.json').read_text())
for name in ['focused-original-test-after-fixtures','source-runtime-build','source-runtime-version']:
    if json.loads((v.EV/(name+'.json')).read_text())['exit_code']!=0:
        raise SystemExit('Required previous phase did not pass: '+name)
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=v.ROOT,text=True).strip()
if head!=candidate['tested_source_head']: raise SystemExit('Candidate source changed')
binaries=json.loads((v.EV/'source-runtime-binaries.json').read_text())
for name,row in binaries.items():
    if row['source_head']!=head or hashlib.sha256(Path(row['path']).read_bytes()).hexdigest()!=row['sha256']:
        raise SystemExit('Source-built fixture changed: '+name)
_,changes=q.snapshot('complete-inputs-before-full-packages')
if changes: raise SystemExit('Complete inputs changed '+repr(changes))
v.run('io-before-full-packages',['vmstat','1','3'])
(v.EV/'io-pressure-before-full-packages.txt').write_text(Path('/proc/pressure/io').read_text())
device_ids=set()
for path in [v.ROOT,Path(os.environ.get('TMPDIR') or '/tmp')]:
    info=path.stat()
    device_ids.add((os.major(info.st_dev),os.minor(info.st_dev)))
stop=threading.Event()
samples=[]
started=time.monotonic()
pressure_path=v.EV/'full-original-packages.pressure.jsonl'
def sample():
    row={'at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'elapsed_seconds':time.monotonic()-started}
    for key,path in [('io_pressure','/proc/pressure/io'),('cpu_pressure','/proc/pressure/cpu'),('memory_pressure','/proc/pressure/memory'),('loadavg','/proc/loadavg')]:
        try: row[key]=Path(path).read_text()
        except OSError as error: row[key]={'unavailable':str(error)}
    try:
        row['diskstats']=[line for line in Path('/proc/diskstats').read_text().splitlines() if tuple(map(int,line.split()[:2])) in device_ids]
    except OSError as error: row['diskstats']={'unavailable':str(error)}
    return row
def sampler():
    with pressure_path.open('x') as out:
        while True:
            row=sample()
            out.write(json.dumps(row)+'\n')
            out.flush()
            samples.append(row['at_utc'])
            if stop.wait(1): break
thread=threading.Thread(target=sampler,daemon=True)
thread.start()
before=resource.getrusage(resource.RUSAGE_CHILDREN)
try:
    code=v.run('full-original-packages',['just','test','--locked','-p','codex-hepta-neuron','-p','codex-hepta-infer-worker-host','--test-threads','2'],v.ROOT/'codex-rs',required=False,extra_env={'HEPTA_COGNITIVE_TEST_CODEX_EXE':str(v.TARGET/'debug/codex')})
finally:
    stop.set()
    thread.join()
after=resource.getrusage(resource.RUSAGE_CHILDREN)
(v.EV/'full-original-packages-resource-usage.json').write_text(json.dumps({'scope':'Full just test command, including its Cargo preparation and all selected tests; not per-WAL-case profiling','child_user_cpu_seconds':after.ru_utime-before.ru_utime,'child_system_cpu_seconds':after.ru_stime-before.ru_stime,'cumulative_children_max_rss_kib':after.ru_maxrss,'pressure_sample_count':len(samples),'observed_device_ids':sorted(device_ids)},indent=2)+'\n')
junit=v.TARGET/'nextest/local/junit.xml'
if junit.is_file(): shutil.copy2(junit,v.EV/'full-original-packages.junit.xml')
_,changes=q.snapshot('complete-inputs-after-full-packages')
if changes: raise SystemExit('Complete inputs changed '+repr(changes))
raise SystemExit(code)

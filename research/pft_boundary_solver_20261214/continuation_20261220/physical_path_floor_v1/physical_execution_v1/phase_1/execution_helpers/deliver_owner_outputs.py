from pathlib import Path
import hashlib,json,os,sys,time,traceback
data=json.load(sys.stdin);started=time.monotonic()
root=Path(data['prepared_root']);phase=data['phase']
report={'schema':'pft.physical-path-floor.owner-transport-delivery.v1','phase':phase,'complete':False,
        'copied_files':[],'source_or_scientific_parameter_changes':0,'owner_jobs_launched':0}
try:
    for item in data['files']:
        relative=Path(item['name'])
        if relative.is_absolute() or '..' in relative.parts:raise ValueError('invalid bound destination')
        path=root/relative
        raw=item['text'].encode()
        if hashlib.sha256(raw).hexdigest()!=item['sha256']:raise ValueError('received bytes changed')
        with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        if hashlib.sha256(path.read_bytes()).hexdigest()!=item['sha256']:raise ValueError('readback differs')
        report['copied_files'].append({'path':item['name'],'bytes':len(raw),'sha256':item['sha256']})
    ledger=root/f'phase_{phase}_transport.json'
    with ledger.open('xb') as f:f.write(data['ledger'].encode());f.flush();os.fsync(f.fileno())
    report.update(complete=True,ledger_sha256=hashlib.sha256(ledger.read_bytes()).hexdigest(),
                  ledger_bytes=ledger.stat().st_size)
except BaseException as error:report.update(error=repr(error),traceback=traceback.format_exc())
finally:
    report['wall_seconds']=time.monotonic()-started
    with (Path(data['task_root'])/f'PHASE{phase}_TRANSPORT_DELIVERY.json').open('x') as f:
        json.dump(report,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    print(json.dumps({'complete':report['complete'],'phase':phase,'files':len(report['copied_files']),'error':report.get('error')}),flush=True)
if not report['complete']:raise SystemExit(1)

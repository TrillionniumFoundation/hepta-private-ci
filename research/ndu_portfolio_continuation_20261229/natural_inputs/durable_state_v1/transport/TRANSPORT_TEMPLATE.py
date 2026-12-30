"""One bounded standard-library crash qualification; preserve all outcomes."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import tempfile
import time
import zipfile
import zlib

PACKET_B64 = None
FREEZE_SHA = '0c42ccc620e3146ee9ae16e51ce0b7dd426ec458c906d4888ac08d2cf57e7d2c'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def archive(members):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as handle:
        for name,raw in sorted(members.items()):
            handle.writestr(name,raw)
    return stream.getvalue()


def main():
    began = time.monotonic()
    os.umask(0o077)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    packet = json.loads(zlib.decompress(base64.b64decode(PACKET_B64,validate=True)))
    if len(packet['files']) != 9 or packet['freeze_sha256'] != FREEZE_SHA:
        raise ValueError('reviewed package extent')
    destination = Path.cwd()
    work = Path(tempfile.mkdtemp(prefix='hepta-durable-state-'))
    source = work/'source'/'durable_state_v1'
    source.mkdir(parents=True)
    public, private = {}, {}
    for name,row in packet['files'].items():
        if name != Path(name).name:
            raise ValueError('source filename contract')
        raw = base64.b64decode(row['base64'],validate=True)
        if len(raw) != row['bytes'] or sha(raw) != row['sha256']:
            raise ValueError('frozen source identity')
        (source/name).write_bytes(raw)
        public['source/durable_state_v1/'+name] = raw
    if sha((source/'SOURCE_FREEZE.json').read_bytes()) != FREEZE_SHA:
        raise ValueError('frozen science contract')
    output = work/'results'
    command = [sys.executable,'-B','-m','durable_state_v1.qualify_durable','--output',str(output),
               '--source-freeze',str(source/'SOURCE_FREEZE.json'),'--freeze-sha256',FREEZE_SHA]
    environment = dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(source.parent))
    out_path,err_path = work/'science.stdout.log',work/'science.stderr.log'
    started = time.monotonic()
    timed_out = False
    with out_path.open('xb') as out,err_path.open('xb') as err:
        process = subprocess.Popen(command,cwd=source.parent,env=environment,
                                   stdout=out,stderr=err,start_new_session=True)
        try:
            code = process.wait(timeout=60)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid,signal.SIGTERM)
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid,signal.SIGKILL)
                process.wait(timeout=3)
            code = 124
    science_seconds = time.monotonic()-started
    public['logs/science.stdout.log'] = out_path.read_bytes()
    public['logs/science.stderr.log'] = err_path.read_bytes()
    if output.exists():
        for path in sorted(output.rglob('*')):
            if path.is_symlink():
                raise ValueError('qualification produced symlink')
            if not path.is_file():
                continue
            relative = path.relative_to(output)
            if relative.parts[0] == 'private_state_fixtures':
                private['results/'+relative.as_posix()] = path.read_bytes()
            elif relative.as_posix() in ('QUALIFICATION.json','FAILED.json','CASES.partial.jsonl'):
                public['results/'+relative.as_posix()] = path.read_bytes()
            else:
                raise ValueError('undeclared qualification artifact')
    primary = output/'QUALIFICATION.json'
    report = json.loads(primary.read_bytes()) if primary.exists() else {}
    unchanged = all(sha((source/name).read_bytes())==row['sha256'] for name,row in packet['files'].items())
    receipt = dict(schema='hepta.durable-state-transport.v1',source_freeze_sha256=FREEZE_SHA,
        source_bundle_sha256=sha(Path(__file__).read_bytes()),source_bytes_unchanged=unchanged,
        scientific_exit_code=code,timed_out=timed_out,scientific_seconds=science_seconds,
        execution_passed=code==0 and report.get('passed') is True and unchanged,
        case_count=report.get('case_count'),actual_neural_model_calls=0,
        working_directory=str(work),scientific_timeout_seconds=60,
        cpu_affinity=sorted(os.sched_getaffinity(0)),rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
        child_peak_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        elapsed_before_archiving_seconds=time.monotonic()-began)
    public['RUN_RECEIPT.json'] = (json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode()
    artifacts = {}
    for name,members in (('durable_public_results.zip',public),('durable_private_fixtures.zip',private)):
        raw = archive(members)
        if len(raw)>4*1024*1024:
            (work/name).write_bytes(raw)
            raise ValueError('bounded artifact retained outside collector')
        with (destination/name).open('xb') as handle:
            handle.write(raw)
        artifacts[name] = dict(bytes=len(raw),sha256=sha(raw),members=len(members),
            private=name=='durable_private_fixtures.zip')
    receipt.update(artifacts=artifacts,complete_transport_seconds=time.monotonic()-began)
    with (destination/'bundle_receipt.json').open('x') as handle:
        json.dump(receipt,handle,sort_keys=True,indent=2)
        handle.write('\n')
    print(json.dumps(receipt),flush=True)
    return 0 if receipt['execution_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

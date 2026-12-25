"""Build a public-profile source envelope without embedding image/model payloads."""
import ast
import base64
import hashlib
import json
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ARCHIVE = Path("/tmp/wsp-diagnosis-repair-7b12/public_cpu_v3_source_only.tar.gz")


def main():
    raw = ARCHIVE.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    assert digest == "4995849b8650e2b19215ed419fb5f0b744c6194bc48ebba093476ae7ca3a022f"
    members = {}
    with tarfile.open(ARCHIVE, "r:gz") as archive:
        for member in archive.getmembers():
            assert member.isfile() and not member.name.startswith("/") and ".." not in Path(member.name).parts
            data = archive.extractfile(member).read()
            members[member.name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    assert len(members) == 25
    wrapper = '''
import base64,hashlib,io,json,os,pathlib,signal,subprocess,sys,tarfile,time,zipfile
work=pathlib.Path.cwd()
program=work/'diagnosis_program_v3'
output=work/'diagnosis_science_v3'
start=time.monotonic()
receipt={'schema':'hepta-public-diagnosis-envelope-v3','completed':False,'science_submissions':0,
         'source_archive_sha256':ARCHIVE_SHA256,'private_inputs':False,'source_Adam_updates':0}
def dump(name,value):
    target=work/name
    temporary=target.with_suffix(target.suffix+'.partial')
    with temporary.open('w') as stream:
        json.dump(value,stream,indent=2,allow_nan=False);stream.write('\\n');stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,target)
try:
    archive=base64.b64decode(PAYLOAD,validate=True)
    assert hashlib.sha256(archive).hexdigest()==ARCHIVE_SHA256
    program.mkdir(exist_ok=False)
    with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz') as source:
        entries=source.getmembers()
        assert len(entries)==len(MEMBERS)
        assert len({entry.name for entry in entries})==len(MEMBERS)
        for entry in entries:
            assert entry.isfile() and entry.name in MEMBERS
            relative=pathlib.Path(entry.name)
            assert not relative.is_absolute() and '..' not in relative.parts
            data=source.extractfile(entry).read()
            assert len(data)==MEMBERS[entry.name]['bytes']
            assert hashlib.sha256(data).hexdigest()==MEMBERS[entry.name]['sha256']
            path=program/relative;path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as stream:stream.write(data)
    receipt['inline_members_verified']=len(MEMBERS)
    receipt['execution_freeze_sha256']=hashlib.sha256((program/'EXECUTION_FREEZE.json').read_bytes()).hexdigest()
    env=dict(os.environ)
    env.update(PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
    receipt['science_submissions']=1
    dump('JOB_PROGRESS.json',receipt)
    with (work/'SCIENCE_STDOUT.log').open('w') as stdout,(work/'SCIENCE_STDERR.log').open('w') as stderr:
        process=subprocess.Popen([sys.executable,str(program/'run_frozen.py'),'--output',str(output)],
                                 cwd=work,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
        try:
            receipt['science_exit_code']=process.wait(timeout=max(1,565-(time.monotonic()-start)))
        except subprocess.TimeoutExpired:
            receipt['science_timed_out']=True
            os.killpg(process.pid,signal.SIGTERM)
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=5)
            receipt['science_exit_code']=process.returncode
    completion=json.loads((output/'COMPLETION.json').read_text()) if (output/'COMPLETION.json').exists() else {}
    progress=json.loads((output/'PROGRESS.json').read_text()) if (output/'PROGRESS.json').exists() else {}
    receipt['science_summary']=completion or progress
    receipt['source_Adam_updates']=completion.get('completed_Adam_updates',progress.get('completed_Adam_updates',0))
    receipt['unrecorded_update_interval']=(completion or progress).get('inflight')
    receipt['completed']=bool(receipt.get('science_exit_code')==0 and completion.get('science_complete') is True
                              and completion.get('completed_Adam_updates')==24000 and completion.get('scored_cases')==3)
except BaseException as error:
    receipt.update(error_type=type(error).__name__,error=str(error)[:1600])
finally:
    receipt['wall_seconds']=time.monotonic()-start
    dump('JOB_SUMMARY.json',receipt)
    with zipfile.ZipFile(work/'DIAGNOSIS_EVIDENCE.zip','w',zipfile.ZIP_DEFLATED) as evidence:
        for name in ['JOB_PROGRESS.json','JOB_SUMMARY.json','SCIENCE_STDOUT.log','SCIENCE_STDERR.log']:
            path=work/name
            if path.is_file():evidence.write(path,name)
        journal=program/'PUBLIC_DOWNLOAD_RECEIPTS.json'
        if journal.is_file():evidence.write(journal,'PUBLIC_DOWNLOAD_RECEIPTS.json')
        if output.exists():
            for path in sorted(output.rglob('*')):
                if path.is_file():evidence.write(path,'science/'+str(path.relative_to(output)))
    print(json.dumps({k:receipt[k] for k in ['completed','science_submissions','source_Adam_updates','wall_seconds']}
                     |{'error':receipt.get('error'),'science_exit_code':receipt.get('science_exit_code')}),flush=True)
'''
    code = "PAYLOAD=" + repr(base64.b64encode(raw).decode()) + "\nARCHIVE_SHA256=" + repr(digest) + "\nMEMBERS=" + repr(members) + "\n" + wrapper
    ast.parse(code)
    body = code.encode(); assert len(body) <= 262144
    target = ROOT / "SOURCE.py"
    with target.open("xb") as stream:
        stream.write(body)
    receipt = {"schema": "heptatrader.wsp.diagnosis_repair.cloud_envelope.v3",
               "source_bytes": len(body), "source_sha256": hashlib.sha256(body).hexdigest(),
               "archive_bytes": len(raw), "archive_sha256": digest, "inline_members": members,
               "profile": "public-ml-600s-work1g-art32m-v1", "provider": "colab", "account": "tomas",
               "accelerator": "cpu", "timeout_seconds": 600,
               "artifacts": ["DIAGNOSIS_EVIDENCE.zip", "JOB_SUMMARY.json"],
               "request_id": "wsp25-7b12-diagnosis-public-v3",
               "model_calls_before_freeze": 0, "optimizer_updates_before_freeze": 0}
    (ROOT / "BUILD_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({k: receipt[k] for k in ["source_bytes", "source_sha256", "archive_bytes", "archive_sha256", "request_id"]}))


if __name__ == "__main__":
    main()

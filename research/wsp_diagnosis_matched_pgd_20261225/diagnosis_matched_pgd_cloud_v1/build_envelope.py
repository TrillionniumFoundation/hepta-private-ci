"""Close the source archive and a bounded public CPU600 wrapper; no dispatch."""
import ast,base64,gzip,hashlib,io,json,tarfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
PROGRAM=ROOT.parent/'diagnosis_matched_pgd_v1'

def main():
    freeze=json.loads((PROGRAM/'EXECUTION_FREEZE.json').read_text());names=sorted(freeze['source_SHA256'])+['EXECUTION_FREEZE.json']
    buffer=io.BytesIO();members={}
    with tarfile.open(fileobj=buffer,mode='w',format=tarfile.USTAR_FORMAT) as archive:
        for name in names:
            data=(PROGRAM/name).read_bytes();pin=hashlib.sha256(data).hexdigest()
            if name!='EXECUTION_FREEZE.json':assert pin==freeze['source_SHA256'][name]
            members[name]={'bytes':len(data),'sha256':pin}
            entry=tarfile.TarInfo(name);entry.size=len(data);entry.mode=0o600;entry.mtime=0
            archive.addfile(entry,io.BytesIO(data))
    payload=gzip.compress(buffer.getvalue(),mtime=0);archive_sha=hashlib.sha256(payload).hexdigest()
    wrapper=r'''
import base64,hashlib,io,json,os,pathlib,signal,subprocess,sys,tarfile,time,zipfile
work=pathlib.Path.cwd();program=work/'matched_pgd_program_v1';output=work/'matched_pgd_science_v1'
started=time.perf_counter();cpu=time.process_time()
record={'schema':'hepta-public-matched-pgd-envelope-v1','completed':False,'science_launch_attempts':0,'science_submissions':0,
        'source_archive_sha256':ARCHIVE_SHA256,'source_training_updates':0,'private_inputs':False}
def dump(name,value):
    p=work/name;t=p.with_name(p.name+'.partial')
    with t.open('w') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(t,p)
try:
    raw=base64.b64decode(PAYLOAD,validate=True);assert hashlib.sha256(raw).hexdigest()==ARCHIVE_SHA256
    program.mkdir(exist_ok=False)
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as archive:
        entries=archive.getmembers();assert len(entries)==len(MEMBERS)==len({e.name for e in entries})
        for entry in entries:
            assert entry.isfile() and entry.name in MEMBERS
            rel=pathlib.Path(entry.name);assert not rel.is_absolute() and '..' not in rel.parts
            data=archive.extractfile(entry).read();pin=MEMBERS[entry.name]
            assert len(data)==pin['bytes'] and hashlib.sha256(data).hexdigest()==pin['sha256']
            path=program/rel;path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as f:f.write(data)
    record['verified_inline_members']=len(MEMBERS)
    env=dict(os.environ);env.update(PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
    record['science_launch_attempts']=1;dump('JOB_PROGRESS.json',record)
    with (work/'SCIENCE_STDOUT.log').open('w') as stdout,(work/'SCIENCE_STDERR.log').open('w') as stderr:
        proc=subprocess.Popen([sys.executable,str(program/'run_once.py'),'--output',str(output)],cwd=work,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
        record['science_submissions']=1;dump('JOB_PROGRESS.json',record)
        try:record['science_exit_code']=proc.wait(timeout=max(1,565-(time.perf_counter()-started)))
        except subprocess.TimeoutExpired:
            record['science_timed_out']=True;os.killpg(proc.pid,signal.SIGTERM)
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait(timeout=5)
            record['science_exit_code']=proc.returncode
    complete=json.loads((output/'COMPLETION.json').read_text()) if (output/'COMPLETION.json').exists() else {}
    progress=json.loads((output/'PROGRESS.json').read_text()) if (output/'PROGRESS.json').exists() else {}
    record['science_summary']=complete or progress
    record['completed']=bool(record.get('science_exit_code')==0 and complete.get('science_complete') is True and
        complete.get('selected_cases')==complete.get('test_replayed_cases')==3 and
        complete.get('completed_PGD_updates')==complete.get('eligible_update_ceiling') and
        complete.get('completed_PGD_updates',999999)<=6144 and complete.get('synthetic_Torch_updates')==128)
except BaseException as error:
    record.update(error_type=type(error).__name__,error=str(error)[:1600])
finally:
    pack_start=time.perf_counter();pack_cpu=time.process_time()
    with zipfile.ZipFile(work/'PGD_EVIDENCE.zip','w',zipfile.ZIP_DEFLATED) as archive:
        for name in ['JOB_PROGRESS.json','SCIENCE_STDOUT.log','SCIENCE_STDERR.log']:
            path=work/name
            if path.is_file():archive.write(path,name)
        for name in ['PROTOCOL.json','EXECUTION_FREEZE.json','EXECUTION_CONTRACT.json','REUSED_INPUT_MANIFEST.json','PUBLIC_DOWNLOAD_RECEIPTS.json']:
            path=program/name
            if path.is_file():archive.write(path,'program/'+name)
        if output.exists():
            for path in sorted(output.rglob('*')):
                if path.is_file():archive.write(path,'science/'+str(path.relative_to(output)))
    record.update(pack_CPU_seconds=time.process_time()-pack_cpu,pack_wall_seconds=time.perf_counter()-pack_start,
                  wrapper_CPU_seconds=time.process_time()-cpu,wrapper_wall_seconds=time.perf_counter()-started,
                  evidence_bytes=(work/'PGD_EVIDENCE.zip').stat().st_size)
    assert record['evidence_bytes']<=33554432
    dump('JOB_SUMMARY.json',record)
    print(json.dumps({k:record[k] for k in ['completed','science_submissions','wrapper_wall_seconds','evidence_bytes']}),flush=True)
'''
    code='PAYLOAD='+repr(base64.b64encode(payload).decode())+'\nARCHIVE_SHA256='+repr(archive_sha)+'\nMEMBERS='+repr(members)+'\n'+wrapper
    ast.parse(code);raw=code.encode();assert len(raw)<=262144
    with (ROOT/'SOURCE.py').open('xb') as f:f.write(raw)
    with (ROOT/'SOURCE_ARCHIVE.tar.gz').open('xb') as f:f.write(payload)
    receipt={'source_bytes':len(raw),'source_SHA256':hashlib.sha256(raw).hexdigest(),'archive_bytes':len(payload),'archive_SHA256':archive_sha,
             'members':members,'profile':'public-ml-600s-work1g-art32m-v1','CPU600':True,'outer_H_seconds':1800,
             'request_id':'wsp25-7b12-diagnosis-pgd-v1','artifacts':['PGD_EVIDENCE.zip','JOB_SUMMARY.json'],'model_calls_before_dispatch':0}
    (ROOT/'BUILD_RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({k:receipt[k] for k in ['source_bytes','source_SHA256','archive_bytes','archive_SHA256','request_id']}))

if __name__=='__main__':main()

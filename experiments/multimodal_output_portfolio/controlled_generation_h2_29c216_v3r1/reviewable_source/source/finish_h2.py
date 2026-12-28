"""Separate complete inert readback and full archives, never numerical replay."""
from pathlib import Path
import argparse,hashlib,json,os,resource,signal,sys,time,traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import h2_io as io
import h2_qualification_contract as Q
from h2_admission import configure

class Journal:
    def __init__(self,path,cap):
        self.path=Path(path);self.cap=cap;self.bytes=0;self.rows=0;self.h=hashlib.sha256();self.closed=False
        self.f=self.path.open('xb');self.f.flush();os.fsync(self.f.fileno());io.sync_directory(self.path.parent)
    def put(self,value):
        if self.closed:raise RuntimeError('Closed readback journal')
        from hl_io import public as project
        raw=io.json_bytes(project(value))
        if self.bytes+len(raw)>self.cap:raise ValueError('Complete finite readback journal cap')
        self.f.write(raw);self.f.flush();os.fsync(self.f.fileno());self.bytes+=len(raw);self.rows+=1;self.h.update(raw)
    def close(self):
        self.f.close();self.closed=True;raw=io.read_file(self.path,self.cap)
        if io.pin(raw)!={'bytes':self.bytes,'sha256':self.h.hexdigest()}:raise ValueError('Whole journal EOF')
        return {'path':str(self.path),**io.pin(raw),'rows':self.rows}

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--source-sha',required=True)
    p.add_argument('--math',required=True);p.add_argument('--output',required=True);p.add_argument('--run-identity',required=True)
    a=p.parse_args();root=Path(a.root).resolve(strict=True);math_root=Path(a.math);out=Path(a.output)
    io.directory(out,exclusive=True);writer=io.Writer(out,file_cap=Q.FILE_CAP,count_cap=Q.MAX_SIDE_FILES,total_cap=Q.READBACK_META_CAP)
    writer.json('REQUEST.json',vars(a));started=time.monotonic();error=None;secondary=[];returned=None;journal=None;journal_pin=None
    source_before=None;archive=None
    resource.setrlimit(resource.RLIMIT_CPU,Q.READER_CPU);resource.setrlimit(resource.RLIMIT_AS,(Q.READER_AS,Q.READER_AS))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def timeout(signum,frame):raise TimeoutError('Fixed reader signal '+str(signum))
    signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout);signal.alarm(Q.READER_WALL-30)
    try:
        source_before=io.source_inventory(root,a.source_sha,Q.SOURCE_CAP);writer.json('SOURCE_BEFORE.json',source_before)
        configure(root)
        process=io.read_json(math_root/'PROCESS.json',Q.META_CAP)
        if process['source_manifest_sha256']!=a.source_sha or process['binding_sha256']!=a.run_identity:
            raise ValueError('Actual same math process/source/binding')
        if process['retention_close'] is None:raise ValueError('No completed retention INDEX; failure prefix remains archived')
        writer.reserve_file(96*1024**2);journal=Journal(out/'READBACK_JOURNAL.jsonl',96*1024**2)
        from h2_readback import whole
        returned=whole(math_root,a.run_identity,process['retention_close']['index'],journal,successful_math=process['passed'])
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        if journal is not None:
            try:journal_pin=journal.close();writer.adopt('READBACK_JOURNAL.jsonl')
            except BaseException as exc:secondary.append({'phase':'journal_close','error':repr(exc)})
        try:
            archive=io.make_archive(math_root,out.parent/'MATH.original.zip',file_cap=Q.FILE_CAP,
                count_cap=Q.MAX_FILES,total_cap=Q.EVIDENCE_CAP+Q.META_CAP,archive_cap=Q.ARCHIVE_CAP)
            writer.json('MATH_ARCHIVE.json',archive)
        except BaseException as exc:secondary.append({'phase':'whole_math_archive','error':repr(exc)})
        try:
            after=io.source_inventory(root,a.source_sha,Q.SOURCE_CAP);writer.json('SOURCE_AFTER.json',after)
            if after!=source_before:raise ValueError('Frozen reader sources unchanged')
        except BaseException as exc:secondary.append({'phase':'source_after','error':repr(exc)})
        signal.alarm(0)
    passed=error is None and not secondary and returned is not None and archive is not None
    result={'schema':'ndu.H2.full-inert-readback.result.v3','passed':passed,'source_manifest_sha256':a.source_sha,
        'run_identity':a.run_identity,'error':error,'preservation_errors':secondary,'returned':returned,
        'journal':journal_pin,'math_archive':None if archive is None else {k:archive[k] for k in ('path','bytes','sha256','member_count')},
        'new_model_native_codec_score_target_calls':0,'wall_seconds':time.monotonic()-started}
    writer.json('RESULT.json',result)
    own=io.make_archive(out,out.parent/'READBACK.original.zip',file_cap=Q.FILE_CAP,
        count_cap=Q.MAX_SIDE_FILES,total_cap=Q.READBACK_META_CAP,archive_cap=192*1024**2)
    io.write_file(out.parent/'READBACK_ARCHIVE.json',io.json_bytes(own),Q.FILE_CAP)
    print(json.dumps({'schema':result['schema'],'passed':passed,'complete_math_archive':archive is not None}),flush=True)
    return 0 if passed else 1

if __name__=='__main__':raise SystemExit(main())

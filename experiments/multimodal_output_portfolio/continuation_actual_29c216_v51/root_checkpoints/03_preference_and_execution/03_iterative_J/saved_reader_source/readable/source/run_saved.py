"""Root-only bounded saved-byte execution; launches no subprocess."""
from pathlib import Path
import argparse
import hashlib
import os
import resource
import sys
import time
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import iwr_contract as R
from reader_io import (Deadline,Writer,Archive,read_file,require,pin,canonical,
                       directory,sync_dir,safe_name,json_bytes,seal_output)
from inert_json import parse_json


def source(root,expected,check):
    raw=read_file(root/'SOURCE_MANIFEST.json',2<<20,check)
    require(pin(raw)['sha256']==expected,'Full independent reader source identity')
    mf=parse_json(raw); total=len(raw)
    for name,p in mf['files'].items():
        safe_name(name); total+=len(read_file(root/name,4<<20,check,p))
        require(total<=8<<20,'Complete bounded reader source closure')
    actual={p.relative_to(root).as_posix() for p in root.rglob('*.py')}
    require(actual=={n for n in mf['files'] if n.endswith('.py')},'No unmanifested reader Python')
    return {'manifest':pin(raw),'payload_count':len(mf['files']),'total_bytes':total}


class Progress:
    """One durable report batch per64 graphs; no per-row durability claim."""
    def __init__(self,writer): self.writer=writer; self.rows=[]; self.sequence=0; self.count=0
    def __call__(self,name,value):
        self.rows.append({'path':name,'value':value}); self.count+=1
        if len(self.rows)==64: self.flush()
    def flush(self):
        if not self.rows: return
        raw=json_bytes({'batch':self.sequence,'reports':self.rows,'each_original_checked_before_batch':True})
        require(len(raw)<=4<<20,'Fixed complete64-report batch byte cap')
        self.writer.write('checked_batches/%04d.json'%self.sequence,raw)
        self.sequence+=1; self.rows=[]


def exclusive(path,raw,check,cap):
    require(len(raw)<=cap,'Bounded terminal metadata'); check()
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,'wb',closefd=False) as f: f.write(raw); f.flush(); os.fsync(f.fileno())
    finally: os.close(fd)
    sync_dir(path.parent)
    require(read_file(path,cap,check)==raw,'Terminal metadata full byte readback')


def main():
    clock=Deadline()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_AS,(R.ADDRESS_SPACE,R.ADDRESS_SPACE))
    resource.setrlimit(resource.RLIMIT_CPU,(R.CPU_SOFT,R.CPU_HARD))
    parser=argparse.ArgumentParser()
    for k in ('root','source-sha','input','input-sha','output'): parser.add_argument('--'+k,required=True)
    args=parser.parse_args(); writer=archive=progress=prior=None
    result=None; primary=None; errors=[]; archive_report=None; loaded=[]; output=None
    try:
        require((sys.float_info.radix,sys.float_info.mant_dig,sys.float_info.max_exp,
                 sys.float_info.min_exp,sys.float_info.rounds)==(2,53,1024,-1021,1),
                'Binary64 host scalars with declared nearest rounding for saved cash wrappers')
        root=Path(args.root)
        require(root.is_absolute() and root.resolve(strict=True)==root
            and root==Path(R.ROOT)/'source_package' and root/'source/run_saved.py'==Path(__file__).resolve(),
            'Independent canonical source/entry namespace')
        prior=source(root,args.source_sha,clock.check)
        output=Path(args.output)
        require(output==Path(R.ROOT)/'first_saved_v1' and output.resolve()==output,'Unique independent reader output')
        directory(output,exclusive=True); writer=Writer(output/'run',clock.check); progress=Progress(writer)
        raw=read_file(Path(args.input),16<<20,clock.check)
        require(pin(raw)['sha256']==args.input_sha,'Full exact root-supplied saved-reader input')
        writer.write('INPUT.original.json',raw); data=parse_json(raw)
        require(set(data)=={'schema','producer_source','producer_archive','archive_report','receipt',
            'producer_source_archive','normal_originals','root_review','resources'}
            and data['schema']=='ndu.iterative-J.saved-input.v1' and data['producer_source']==R.PRODUCER_SOURCE
            and data['resources']==R.resources(),'Exact independent saved-only source/input/resource profile')
        def load(desc,name,cap):
            require(type(desc) is dict and set(desc)=={'path','bytes','sha256'},'Full actual file descriptor '+name)
            body=read_file(Path(desc['path']),cap,clock.check,desc); loaded.append(desc)
            writer.write(name,body); return body
        review_raw=load(data['root_review'],'ROOT_REVIEW.original.json',16<<20); review=parse_json(review_raw)
        identity=hashlib.sha256(canonical({k:v for k,v in data.items() if k!='root_review'})).hexdigest()
        require(review.get('schema')=='ndu.iterative-J.saved-root-review.v1'
            and review.get('source_manifest_sha256')==args.source_sha and review.get('input_identity')==identity
            and all(review.get(k) is True for k in R.REVIEW_FLAGS)
            and review.get('global_first_run_assertion') is None and review.get('new_scientific_execution_authorized') is False
            and type(review.get('actual_origin_records')) is list and 1<=len(review['actual_origin_records'])<=64,
            'Root must supply actual completed admission; no defaults become PASS')
        for i,d in enumerate(review['actual_origin_records']): load(d,'root_origins/%02d.original'%i,16<<20)
        fs=os.statvfs(output); free=fs.f_bavail*fs.f_frsize
        writer.json('DISK_BEFORE.json',{'free_bytes':free,'required_free_bytes':5<<30})
        require(free>=5<<30,'Bounded report plus complete output archive reserve')
        require(data['producer_archive']['path']==R.PRODUCER_ROOT+'/first_iterative_v1/ORIGINALS.zip'
            and data['archive_report']['path']==R.PRODUCER_ROOT+'/first_iterative_v1/ARCHIVE_REPORT.json'
            and data['receipt']['path']==R.PRODUCER_ROOT+'/first_iterative_v1/RECEIPT.json',
            'Exact frozen actual producer paths, not another profile')
        receipt=parse_json(load(data['receipt'],'producer/RECEIPT.original.json',2<<20))
        report=parse_json(load(data['archive_report'],'producer/ARCHIVE_REPORT.original.json',128<<20))
        source_raw=load(data['producer_source_archive'],'producer/SOURCE_ORIGINALS.zip',8<<20)
        require(pin(source_raw)==R.PRODUCER_ZIP,'Exact full scientific source archive')
        normal={}; require(set(data['normal_originals'])=={'request','start','status','logs'},'Four complete actual normals')
        for name,d in data['normal_originals'].items(): normal[name]=load(d,'normal_envelopes/'+name+'.original.json',16<<20)
        expected={k:data['producer_archive'][k] for k in ('bytes','sha256')}
        require({k:receipt['archive'][k] for k in ('bytes','sha256')}==expected
            and receipt['archive']['path']==data['producer_archive']['path'],'Actual receipt whole archive identity')
        archive=Archive(data['producer_archive']['path'],expected,report,clock.check)
        binding_raw=archive.raw('BINDING.original.json'); binding=parse_json(binding_raw)
        import normal as normals
        normal_report=normals.verify(normal,archive.json('REQUEST.json'),pin(binding_raw)['sha256'],receipt,writer.write)
        from iwr_pipeline import verify
        result=verify(archive,binding,receipt,source_raw,clock.check,progress)
        progress.flush(); archive.stable()
        result.update(schema=R.PROFILE,reader_source=args.source_sha,input_identity=identity,
            original_archive=expected,actual_normal=normal_report,
            every_original_member_SHA_CRC_EOF_checked=True,
            checked_report_batches=progress.sequence,checked_report_rows=progress.count,
            old_prior_archives_reaudited_here=False,producer_success_required=True,
            no_reexecution_of_exp_log_cubic_codec_native_Torch_or_targets=True)
        writer.json('RESULT.json',result)
    except BaseException as exc:
        primary={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        work_end=time.monotonic(); clock.close()
        if writer is not None:
            if primary is not None:
                try: writer.json('FAILED_PREFIX.json',primary)
                except BaseException as exc: errors.append({'phase':'primary','error':repr(exc)})
            if progress is not None:
                try: progress.flush()
                except BaseException as exc: errors.append({'phase':'progress','error':repr(exc)})
        if archive is not None:
            try: archive.close()
            except BaseException as exc: errors.append({'phase':'archive_after','error':repr(exc)})
        if writer is not None:
            try:
                clock.check(); after=source(Path(args.root),args.source_sha,clock.check)
                require(prior==after,'Complete reader source before/after identity')
                writer.json('SOURCE_BEFORE.json',prior); writer.json('SOURCE_AFTER.json',after)
                for desc in loaded: read_file(Path(desc['path']),128<<20,clock.check,desc)
                passed=primary is None and not errors and result is not None and result.get('passed') is True
                use=resource.getrusage(resource.RUSAGE_SELF)
                writer.json('PROCESS.json',{'passed_before_archive':passed,'error':primary,'preservation_errors':errors,
                    'work_wall_seconds':work_end-clock.start,'absolute_closing_offset':clock.end-clock.start,
                    'user_cpu_seconds':use.ru_utime,'system_cpu_seconds':use.ru_stime,'max_rss_kib':use.ru_maxrss,
                    'new_scientific_calls':0,'whole_hard_or_gradient_recomputation':False,'resources':R.resources()})
                clock.check(); archive_report=seal_output(writer,output/'ORIGINALS.zip',clock.check)
                exclusive(output/'ARCHIVE_REPORT.json',json_bytes(archive_report),clock.check,128<<20)
            except BaseException as exc: errors.append({'phase':'source_input_process_archive_close','error':repr(exc)})
        clock.check()
        receipt={'schema':'ndu.iterative-J.saved-receipt.v1','passed':bool(primary is None and not errors and result and archive_report),
            'error':primary,'preservation_errors':errors,'archive':None if archive_report is None else
            {k:archive_report[k] for k in ('path','bytes','sha256','member_count','passed')},
            'elapsed_seconds':time.monotonic()-clock.start,'new_scientific_calls':0,
            'absolute_deadline_only_guarantees_existing_durable_prefix':True,'automatic_retry':False}
        if output is not None and writer is not None: exclusive(output/'RECEIPT.json',json_bytes(receipt),clock.check,2<<20)
        clock.check(); print(__import__('json').dumps(receipt,sort_keys=True,allow_nan=False),flush=True)
        clock.check(); os._exit(0 if receipt['passed'] else 1)


if __name__=='__main__': main()

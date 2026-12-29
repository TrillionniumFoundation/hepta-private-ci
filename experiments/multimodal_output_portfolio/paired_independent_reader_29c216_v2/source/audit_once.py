"""Root-only once entry: immutable saved data, inert decoding, no candidate imports."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import resource
import signal
import sys
import time
import traceback
import zipfile

PROFILE='ndu.mm4.hard-lower.independent-saved-reader.recovery.v2'
OWNED='/home/qian-qi/work/ndu-hard-lower-paired-independent-readback-29c21622-v2'
WORK_SECONDS=1500
FINAL_SECONDS=90
CPU=(1300,1400)
AS_BYTES=2<<30
OUTPUT_BYTES=96<<20
FILE_BYTES=48<<20
MAX_FILES=512

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode('ascii')

def identity(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)

def directory(path):
    if path.exists():
        if path.is_symlink() or not path.is_dir():raise ValueError('Plain audit output directory')
        return
    directory(path.parent);path.mkdir();sync_dir(path);sync_dir(path.parent)

def source_identity(root,expected):
    raw=(root/'SOURCE_MANIFEST.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('Exact reader source manifest')
    manifest=json.loads(raw);files={'SOURCE_MANIFEST.json':identity(raw)}
    for name,wanted in manifest['files'].items():
        rel=Path(name)
        if rel.is_absolute() or '..' in rel.parts:raise ValueError('Confined reader source')
        path=root/rel
        if path.is_symlink() or not path.is_file() or path.stat().st_size>FILE_BYTES:raise ValueError('Plain bounded reader source')
        actual=identity(path.read_bytes())
        if actual!=wanted:raise ValueError('Reader source differs: '+name)
        files[name]=actual
    permitted={name for name in manifest['files'] if name.startswith('source/')}
    found={p.relative_to(root).as_posix() for p in (root/'source').rglob('*') if p.is_file()}
    if found!=permitted:raise ValueError('No extra module, bytecode or native extension in analysis source')
    return {'manifest':identity(raw),'files':files,'candidate_imports':0}

class Output:
    def __init__(self,root):
        self.root=root;self.files={};self.bytes=0;self.rows=0;self.journal_bytes=0
        self.journal=(root/'SAVED_AUDIT.jsonl').open('xb')
        self.journal.flush();os.fsync(self.journal.fileno());self.sync()
    def sync(self):
        fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    def raw(self,name,raw):
        rel=Path(name)
        if rel.is_absolute() or '..' in rel.parts or type(raw) is not bytes or len(raw)>FILE_BYTES:
            raise ValueError('Bounded output original')
        if len(self.files)>=MAX_FILES or self.bytes+self.journal_bytes+len(raw)>OUTPUT_BYTES:
            raise ValueError('Whole audit output ceiling; never truncate')
        path=self.root/rel;directory(path.parent)
        with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        if path.read_bytes()!=raw:raise OSError('Audit output full readback')
        self.files[name]=identity(raw);self.bytes+=len(raw);return self.files[name]
    def save(self,name,value):return self.raw(name,canonical(value))
    def observe(self,value):
        raw=canonical(value)
        if len(raw)>FILE_BYTES or self.bytes+self.journal_bytes+len(raw)>OUTPUT_BYTES:
            raise ValueError('Complete audit journal budget')
        self.journal.write(raw);self.journal.flush();os.fsync(self.journal.fileno())
        self.rows+=1;self.journal_bytes+=len(raw)
    def close(self):
        self.journal.close();p=self.root/'SAVED_AUDIT.jsonl'
        h=hashlib.sha256();size=0
        with p.open('rb') as f:
            for block in iter(lambda:f.read(1<<20),b''):h.update(block);size+=len(block)
        if size!=self.journal_bytes:raise OSError('Complete audit journal EOF')
        self.files[p.name]={'bytes':size,'sha256':h.hexdigest()};self.bytes+=size;self.journal_bytes=0
        self.sync()

def preserve(output):
    """Whole output ZIP streaming, followed by every member SHA/CRC/EOF."""
    files={p.relative_to(output.root).as_posix():p for p in output.root.rglob('*') if p.is_file()}
    if len(files)>MAX_FILES or sum(p.stat().st_size for p in files.values())>OUTPUT_BYTES:
        raise ValueError('Fixed final audit archive admission')
    path=output.root.parent/(output.root.name+'.original.zip')
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=3,allowZip64=True) as z:
        for name,p in sorted(files.items()):
            if p.is_symlink():raise ValueError('Audit output symlink')
            with p.open('rb') as source,z.open(name,'w') as target:
                for block in iter(lambda:source.read(1<<20),b''):target.write(block)
    with path.open('rb') as stream:os.fsync(stream.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    if path.stat().st_size>OUTPUT_BYTES:raise ValueError('Audit ZIP cap')
    from archive_saved import SavedZip
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1<<20),b''):h.update(block)
    binding={'path':str(path),'bytes':path.stat().st_size,'sha256':h.hexdigest()}
    checked=SavedZip(binding,max_archive_bytes=OUTPUT_BYTES,max_members=MAX_FILES,
                     max_raw_bytes=OUTPUT_BYTES,max_member_bytes=FILE_BYTES,deadline_check=lambda:None)
    try:
        if set(checked.inventory)!=set(files):raise ValueError('Whole audit ZIP membership')
        for name,p in files.items():
            wanted=identity(p.read_bytes());actual=checked.inventory[name]
            if any(actual[k]!=wanted[k] for k in wanted):raise ValueError('Whole audit ZIP word identity')
        checked.verify_unchanged()
        return {'archive':binding,'members':checked.inventory,'all_SHA_CRC_EOF_checked':True}
    finally:checked.close()

def run(args):
    started=time.monotonic();root=Path(args.root).resolve();outpath=Path(args.output)
    if str(root)!=OWNED+'/source_package' or str(outpath)!=OWNED+'/first_independent_readback_v2':
        raise ValueError('One declared root and unique actual output; no retry namespace')
    outpath.mkdir();sync_dir(outpath);sync_dir(outpath.parent);output=Output(outpath)
    resource.setrlimit(resource.RLIMIT_CPU,CPU);resource.setrlimit(resource.RLIMIT_AS,(AS_BYTES,AS_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_FSIZE,(OUTPUT_BYTES,OUTPUT_BYTES))
    available=os.sched_getaffinity(0);os.sched_setaffinity(0,{min(available)})
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[key]='1'
    sys.dont_write_bytecode=True
    def alarm(_signum,_frame):raise TimeoutError('Fixed inert audit deadline; no retry or scientific replay')
    signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGXCPU,alarm);signal.alarm(WORK_SECONDS)
    def checkpoint():
        if time.monotonic()-started>WORK_SECONDS:raise TimeoutError('Fixed full saved-data budget')
    primary=None;cleanup=[];archives={};arms={};before=None;result=None
    try:
        before=source_identity(root,args.source_sha);output.save('SOURCE_BEFORE.json',before)
        for name in before['files']:
            output.raw('reader_source/'+name,(root/name).read_bytes())
        binding_raw=Path(args.binding).read_bytes()
        if identity(binding_raw)['sha256']!=args.binding_sha:raise ValueError('Whole root-approved audit binding')
        output.raw('ROOT_BINDING.original.json',binding_raw);binding=json.loads(binding_raw)
        expected_auth={'saved_data_readback':True,'model':False,'candidate':False,'native':False,'target_source':False,'H':False}
        if binding['profile']!=PROFILE or binding['source_manifest_sha256']!=args.source_sha or binding['authorization']!=expected_auth:
            raise ValueError('Root explicitly authorizes only this saved-data reader')
        if binding['output']!=str(outpath) or binding['retry'] is not False:raise ValueError('One create-only audit output')
        sys.path.insert(0,str(root/'source'))
        import numpy as np
        from reader_io import require,read,exact,pin,decode
        from archive_saved import SavedZip
        from normal_saved import verify_normal
        from control_join import ARCHIVES,JOB,MF,RUN,verify_source,verify_entry_controls,verify_arm_controls,set_joint_export
        from cas_saved import Evidence
        from graphs_saved import ArmSaved
        from arrays_saved import verify_arrays
        from relations_saved import verify_relations,verify_pair
        require(exact(binding['archives'],ARCHIVES),'only fixed actual three archives, no arbitrary target paths')
        inputs={}
        for name,wanted in binding['originals'].items():
            rel=Path(wanted['member']);require(not rel.is_absolute() and '..' not in rel.parts
                    and str(rel).startswith('inputs/'),'source-pinned original normal/receipt only')
            raw=read(root/rel,wanted);inputs[name]=raw
            output.raw('actual_controls/'+name+'.original.json',raw)
        require(set(inputs)=={'request','start','status','logs','receipt'},'five complete fixed actual control originals')
        normal,streams=verify_normal(inputs['status'],[inputs['logs']],JOB,output.raw,'original_normal')
        output.save('READER_ENVIRONMENT.json',{'python':sys.version,'executable':sys.executable,
            'numpy':np.__version__,'cpu_affinity':sorted(os.sched_getaffinity(0)),
            'limits':{'cpu_soft_hard':CPU,'address_space':AS_BYTES,'work_seconds':WORK_SECONDS,
                      'final_seconds':FINAL_SECONDS,'complete_output_bytes':OUTPUT_BYTES},
            'candidate_imports':0,'subprocesses':0,'H_calls':0})
        for name in ('control','joint','direct'):
            archives[name]=SavedZip(binding['archives'][name],max_archive_bytes=9<<28,max_members=100000,
                max_raw_bytes=8<<30,max_member_bytes=32<<20,deadline_check=checkpoint)
            output.save(name+'.ARCHIVE_INVENTORY.json',{'original':binding['archives'][name],
                'expanded_bytes':archives[name].expanded_bytes,'members':archives[name].inventory,
                'whole_SHA_all_CRC_complete_EOF':True})
        require(len(archives['control'].inventory)==223,'all223 original control and frozen source members')
        sources={name:verify_source(archive,output.observe) for name,archive in archives.items()}
        require(exact(sources['control'],sources['joint']) and exact(sources['control'],sources['direct']),
                'same187 exact source members in all three actual archives')
        paired=verify_entry_controls(inputs['request'],inputs['start'],streams,inputs['receipt'],archives['control'],output.observe)
        set_joint_export(archives['joint'].member('FROZEN_LOWER_EXPORT.json',32<<20))
        array_results={};relations={};scans={}
        for name in ('joint','direct'):
            reader_report=verify_arm_controls(archives['control'],archives[name],name,paired,sources[name],output.observe)
            evidence=Evidence(archives[name],name,RUN);arm=ArmSaved(evidence,output.observe,checkpoint);arms[name]=arm
            scans[name]=arm.scan()
            for field in ('logical_captures','recorder_by_phase','lower_inner','terminal_returns','native_commands','native_returns','native_operations'):
                require(exact(scans[name]['counts'][field],reader_report['whole_readback']['counts'][field]),
                        'new full readback independently matches original retained count '+field)
            array_results[name]=verify_arrays(arm,archives['control'],output.observe)
            relations[name]=verify_relations(arm,archives['control'],array_results[name],output.observe)
            output.save(name+'.NATIVE_ORIGINALS.json',scans[name]['native'])
            output.save(name+'.ARRAY_WORD_RELATIONS.json',array_results[name]['report'])
            output.save(name+'.SAVED_METRIC_RELATIONS.json',relations[name])
        pair=verify_pair(arms['joint'],arms['direct'],array_results['joint'],array_results['direct'],
                         relations['joint'],relations['direct'],archives['control'],output.observe)
        recorder=sum(sum(v['request'] for v in s['counts']['recorder_by_phase'].values()) for s in scans.values())
        require(recorder==4732 and sum(s['payloads'] for s in scans.values())==640
                and sum(s['counts']['terminal_returns'] for s in scans.values())==40
                and sum(s['counts']['lower_inner']['return'] for s in scans.values())==200,'all fixed two-arm matrices complete')
        result={'schema':PROFILE,'passed':True,'source_manifest_sha256':args.source_sha,'actual_job_id':JOB,
            'original_source_manifest_sha256':MF,'original_run_identity':RUN,'normal':normal,
            'archives':binding['archives'],'Recorder_calls':recorder,'hard_payloads':640,
            'lower_provider_returns':40,'lower_inner_returns':200,'native_commands':42,'LINEARIZE':32,'VJP':8,
            'native_callbacks':167,'same_original_arrays':58,'same_before_static_payloads':128,
            'full_graph_counts':{k:{field:v for field,v in s.items() if field!='native'} for k,s in scans.items()},
            'pair':pair,'new_model_native_codec_score_target_calls':0,'candidate_imports':0,
            'not_a_new_scientific_qualification':True,'ordinary_saved_float_relations_not_new_IEEE_certificate':True}
    except BaseException as error:
        primary={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
        try:output.observe({'kind':'independent_audit_failure_prefix','error':primary})
        except BaseException as saved:cleanup.append({'stage':'failure_prefix','error':repr(saved)})
    signal.alarm(FINAL_SECONDS)
    for name,arm in arms.items():
        try:arm.evidence.close()
        except BaseException as error:cleanup.append({'stage':name+'_cache_close','error':repr(error)})
    for name,archive in archives.items():
        try:
            archive.deadline_check=lambda:None
            archive.verify_unchanged()
            output.save(name+'.INPUT_AFTER.json',{'original':archive.binding,'unchanged_full_SHA':True})
        except BaseException as error:cleanup.append({'stage':name+'_original_after','error':repr(error)})
        finally:archive.close()
    try:
        after=source_identity(root,args.source_sha);output.save('SOURCE_AFTER.json',after)
        if before is None or after!=before:raise ValueError('Reader source changed or incomplete admission')
    except BaseException as error:cleanup.append({'stage':'reader_source_after','error':repr(error)})
    passed=primary is None and not cleanup and result is not None
    process={'schema':PROFILE+'.process','passed_before_archive':passed,'original_error':primary,'cleanup_errors':cleanup,
        'wall_seconds':time.monotonic()-started,'resource_self':list(resource.getrusage(resource.RUSAGE_SELF)),
        'new_children':0,'new_scientific_calls':0,'retry':False}
    archive_report=None
    try:
        output.save('PROCESS.json',process)
        output.save('RESULT.json',result if passed else {'schema':PROFILE,'passed':False,'original_error':primary,
                    'cleanup_errors':cleanup,'partial_result':result,'original_science_status_not_changed':True})
        output.close();output.save('OUTPUT_INDEX.json',{'files':output.files.copy(),'journal_rows':output.rows,'total_bytes':output.bytes})
        archive_report=preserve(output)
    except BaseException as error:
        cleanup.append({'stage':'complete_audit_archive','error':repr(error)});passed=False
    final={'schema':PROFILE+'.receipt','passed':passed and archive_report is not None,'original_error':primary,
        'cleanup_errors':cleanup,'archive':None if archive_report is None else archive_report['archive'],
        'whole_archive_readback':archive_report is not None,'not_a_new_scientific_run':True,'retry':False}
    receipt=outpath.parent/(outpath.name+'.RECEIPT.json')
    with receipt.open('xb') as f:f.write(canonical(final));f.flush();os.fsync(f.fileno())
    sync_dir(receipt.parent);output.sync();signal.alarm(0)
    print(json.dumps({'passed':final['passed'],'archive':final['archive'],'original_error':primary,
                      'cleanup_errors':cleanup,'new_scientific_calls':0},sort_keys=True),flush=True)
    return 0 if final['passed'] else 1

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('root','source-sha','binding','binding-sha','output'):p.add_argument('--'+key,required=True)
    raise SystemExit(run(p.parse_args()))

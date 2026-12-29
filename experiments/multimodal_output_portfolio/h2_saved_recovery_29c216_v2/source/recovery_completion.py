"""Original R1 completion closure copied with new resource/profile checks."""
from pathlib import Path
import hashlib,zipfile
import h2_saved_contract as C
import h2_saved_io as io
from h2_saved_normal import verify_normal
from h2_saved_completion import descriptor,admit_completion as admit_original_completion
import recovery_contract as R


def admit_new_completion(value,expected_request,source_sha,retain,checkpoint,prefix):
    io.require(set(value)=={'normal_request','normal_start','normal_status','normal_pages','receipt'},'complete real stage custody')
    reqraw=descriptor(value['normal_request'],1<<20);req=io.decode(reqraw)
    startraw=descriptor(value['normal_start'],1<<20);start=io.tool_object(startraw);job=start['job']
    io.require(io.exact(req,expected_request),'actual stage normal uses exact frozen command/resources')
    io.require(type(start.get('reused')) is bool,
        'retain actual canonical same-key start observation; completed normal supplies execution outcome')
    for k in ('args','cwd','executable','host','idempotency_key'):
        io.require(io.exact(job[k],req[k]),'same actual stage request/start '+k)
    retain(prefix+'.REQUEST.original.json',reqraw);retain(prefix+'.START.original.json',startraw)
    normal,streams=verify_normal(descriptor(value['normal_status'],1<<20),
        [descriptor(p,4<<20) for p in value['normal_pages']],job['id'],retain,prefix)
    receipt_raw=descriptor(value['receipt'],C.FILE_CAP);receipt=io.decode(receipt_raw)
    retain(prefix+'.RECEIPT.original.json',receipt_raw)
    announcement=io.decode(streams['stdout'],1<<20)
    io.require(announcement.get('passed') is True and announcement['receipt_sha256']==io.pin(receipt_raw)['sha256']
        and receipt['passed'] is True and receipt['reader_source_manifest_sha256']==source_sha,
        'real successful normal stdout binds complete stage receipt')
    root=Path(receipt['output']);archive=receipt['archive'];wanted=archive['members']
    io.require(root==Path(req['args'][req['args'].index('--output')+1]),'same create-only stage output')
    ap=archive['archive'];io.require(Path(ap['path'])==root.with_name(root.name+'.original.zip'),
        'same owned small readback archive')
    io.require(io.exact(io.stream_pin(ap['path'],C.ZIP_CAP,checkpoint),{k:ap[k] for k in ('bytes','sha256')}),'complete stage ZIP SHA/EOF')
    with zipfile.ZipFile(ap['path']) as z:
        io.require(len(z.infolist())==len(wanted) and len(set(z.namelist()))==len(wanted)
            and set(z.namelist())==set(wanted),'complete stage archive members')
        for info in z.infolist():
            checkpoint();io.relative(info.filename);io.require(not info.is_dir() and '/' not in info.filename
                and info.file_size==wanted[info.filename]['bytes'] and info.file_size<=C.OUTPUT_CAP,'flat bounded stage originals')
            h=hashlib.sha256();n=0
            with z.open(info) as f:
                for block in iter(lambda:f.read(1<<20),b''):
                    checkpoint();h.update(block);n+=len(block)
            io.require(io.exact({'bytes':n,'sha256':h.hexdigest()},wanted[info.filename]),'stage member complete SHA/CRC/EOF')
        for name in ('REQUEST.json','PROCESS.json','RESULT.json','SOURCE_BEFORE.json','SOURCE_AFTER.json'):
            raw=z.read(name);io.require(io.read(root/name,C.OUTPUT_CAP,wanted[name])==raw,'loose stage control equals archived original')
        original_request=io.decode(z.read('REQUEST.json'))
        process=io.decode(z.read('PROCESS.json'));result=io.decode(z.read('RESULT.json'))
        before=io.decode(z.read('SOURCE_BEFORE.json'));after=io.decode(z.read('SOURCE_AFTER.json'))
        argv=req['args'];stage=argv[argv.index('--stage')+1]
        task=argv[argv.index('--task')+1] if '--task' in argv else None
        argument_names=('root','source-sha','binding','binding-sha','stage','output',
            'plan','plan-sha','task','completions','completions-sha')
        actual_arguments={name.replace('-','_'):(argv[argv.index('--'+name)+1]
            if '--'+name in argv else None) for name in argument_names}
        io.require(io.exact(original_request,actual_arguments),
            'archived original argparse inputs equal the complete actual normal argv')
        io.require(io.exact(before,after) and before['manifest_sha256']==source_sha
            and process['passed_before_archive'] is True and process['error'] is None and not process['preservation_errors']
            and io.exact(process['index_after'],C.INDEX_PIN) and process['new_scientific_calls']==0
            and process['binding_sha256']==receipt['binding_sha256']==argv[argv.index('--binding-sha')+1]
            and process['stage']==receipt['stage']==stage and process['task']==receipt['task']==task
            and io.exact(process['fixed_limits'],R.RESOURCE[stage]) and process['work_expired'] is False,
            'same immutable saved-reader source/input and complete stage process')
        from recovery_resource import evaluate_saved
        gate=io.decode(z.read('RESOURCE_ADMISSION.json'))
        mem=z.read('RESOURCE_MEMINFO.original.txt');psi=z.read('RESOURCE_MEMORY_PSI.original.txt')
        io.require(io.exact(gate,evaluate_saved(stage,mem,psi,gate['observed_unix_ns']))
            and gate['passed'] is True,'actual archived live-resource originals satisfy the new fixed gate')
    io.require(receipt.get('profile')==process.get('profile')==R.PROFILE
        and receipt.get('original_job_restarted') is False
        and process.get('original_job_restarted') is False,'new independent saved recovery profile')
    normal['retained_start_reused']=start['reused']
    normal['retained_start_launch']=start.get('launch')
    return {'root':root,'receipt':receipt,'normal':normal,'result':result,'members':wanted,
        'archive_bytes':ap['bytes']}


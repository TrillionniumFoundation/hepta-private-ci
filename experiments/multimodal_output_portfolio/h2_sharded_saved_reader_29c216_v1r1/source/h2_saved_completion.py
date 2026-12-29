"""Real normal/ZIP stage closure and one global coverage join; no tool calls."""
from pathlib import Path
import hashlib,zipfile
import h2_saved_contract as C
import h2_saved_io as io
from h2_saved_normal import verify_normal


def normal_request(source_root,source_sha,binding_path,binding_sha,stage,output,*,plan_path=None,plan_sha=None,task=None,
                   completions_path=None,completions_sha=None):
    args=['-I','-B','-u',str(Path(source_root)/'source/h2_saved_runner.py'),
        '--root',str(source_root),'--source-sha',source_sha,'--binding',str(binding_path),'--binding-sha',binding_sha,
        '--stage',stage,'--output',str(output)]
    if stage!='plan':args+=['--plan',str(plan_path),'--plan-sha',plan_sha]
    if task is not None:args+=['--task',task]
    if stage=='join':args+=['--completions',str(completions_path),'--completions-sha',completions_sha]
    limits=C.RESOURCE[stage];ident=task if task is not None else stage
    return {'host':'rog','cwd':C.NEW_ROOT,'executable':'/usr/bin/python3.14','args':args,
        'timeout_seconds':limits['work_wall']+limits['close_wall']+60,'memory_max_bytes':limits['as_bytes'],
        'cpu_quota_percent':100,'nice':15,'idempotency_key':'ndu-h2-saved-'+ident+'-29c21622-v1r1'}


def descriptor(value,cap=C.FILE_CAP):
    io.require(type(value) is dict and set(value)=={'path','bytes','sha256'} and Path(value['path']).is_absolute(),
        'actual original file descriptor, no null success field')
    return io.read(value['path'],cap,value)


def admit_completion(value,expected_request,source_sha,retain,checkpoint,prefix):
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
            and io.exact(process['fixed_limits'],C.RESOURCE[stage]) and process['work_expired'] is False,
            'same immutable saved-reader source/input and complete stage process')
    normal['retained_start_reused']=start['reused']
    normal['retained_start_launch']=start.get('launch')
    return {'root':root,'receipt':receipt,'normal':normal,'result':result,'members':wanted,
        'archive_bytes':ap['bytes']}


def join_completed(binding,source_root,source_sha,binding_path,binding_sha,plan,plan_path,plan_sha,
                   completion_path,completion_sha,retain,journal,checkpoint):
    from h2_saved_join import Joined
    raw=io.read(completion_path,C.PLAN_CAP);io.require(io.pin(raw)['sha256']==completion_sha,'root complete stage-input binding')
    comp=io.decode(raw,C.PLAN_CAP)
    io.require(set(comp)=={'schema','plan','tasks'} and comp['schema']=='ndu.H2.actual-stage-completions.v1'
        and set(comp['tasks'])=={t['id'] for t in plan['tasks']},'all actual saved stages, no absent/reconstructed output')
    out=Path(binding['output_root']);plan_req=normal_request(source_root,source_sha,binding_path,binding_sha,'plan',out/'plan')
    admitted=admit_completion(comp['plan'],plan_req,source_sha,retain,checkpoint,'PLAN_NORMAL')
    io.require(Path(plan_path)==admitted['root']/'PLAN.json' and io.pin(io.read(plan_path,C.PLAN_CAP))['sha256']==plan_sha,
        'partition from actual successful source-admitted planning normal')
    io.require(io.exact(io.stream_pin(plan_path,C.PLAN_CAP,checkpoint),admitted['members']['PLAN.json'])
        and io.exact({k:plan['input_files'][k] for k in ('bytes','sha256')},
                     admitted['members']['INPUT_FILES.jsonl']),
        'same exact archived complete plan and full original-file inventory')
    from h2_saved_admission import index as read_index
    index=read_index(binding['math_root']);joined=Joined(index,plan,journal,checkpoint);total_archive=admitted['archive_bytes']
    normals={};blob_names=sorted(index['blobs'])
    for task in plan['tasks']:
        checkpoint();kind=task['kind'];task_id=task['id'];expected=normal_request(source_root,source_sha,binding_path,binding_sha,
            kind,out/task_id,plan_path=plan_path,plan_sha=plan_sha,task=task_id)
        saved=admit_completion(comp['tasks'][task_id],expected,source_sha,retain,checkpoint,task_id)
        total_archive+=saved['archive_bytes'];io.require(total_archive<=C.COMPLETED_REPORT_BYTES_CAP,'bounded total saved-stage report input')
        result=saved['result'];io.require(result['complete_slice'] is True and io.exact(result['task'],task)
            and io.exact(result['actual'],task['declared']),'whole exactly planned successful slice')
        pending=None;validation=None;number=task['begin']
        for row in io.lines(saved['root']/'JOURNAL.jsonl',saved['members']['JOURNAL.jsonl']):
            checkpoint();tag=row['kind']
            if tag==kind+'_request':
                io.require(pending is None and row['ordinal']==number,'every actual read request precedes its full return')
                if kind=='graph':io.require(io.exact(row['entry'],index['entries'][number]),'same whole graph request')
                elif kind=='comparison':io.require(io.exact(row['descriptor'],index['comparisons'][number]),'same comparison request')
                else:io.require(row['sha256']==blob_names[number],'same ordered unique CAS request')
                pending=row
            elif kind=='graph' and tag=='graph_validation_return':
                io.require(pending is not None and validation is None and row['ordinal']==number
                    and io.exact(row['entry'],index['entries'][number]),'complete actual graph validation return')
                validation=row['returned'];io.require(validation['passed'] is True,'full original graph validator passed')
            elif kind=='graph' and tag=='graph_projection_return':
                io.require(pending is not None and validation is not None and row['ordinal']==number
                    and io.exact(row['entry'],index['entries'][number]),'projection from same original validated graph')
                joined.accept_graph(row['entry'],validation,io.unpack(row['value']));number+=1;pending=validation=None
            elif kind=='cas' and tag=='cas_return':
                name=blob_names[number];p=index['blobs'][name]
                io.require(pending is not None and row['ordinal']==number and row['sha256']==name
                    and io.exact(pending['descriptor'],p) and io.exact(row['raw'],{k:p[k] for k in ('bytes','sha256')})
                    and io.exact(row['compressed'],p['compressed']) and name not in joined.cas,'all unique complete CAS reads')
                joined.cas.add(name);joined.raw_bytes+=p['bytes'];joined.disk_bytes+=p['compressed']['bytes'];number+=1;pending=None
            elif kind=='comparison' and tag=='comparison_return':
                p=index['comparisons'][number];v=row['original'];seq=v['entry']['sequence']
                io.require(pending is not None and row['ordinal']==number and io.exact(row['descriptor'],p)
                    and io.exact(v['entry'],index['entries'][seq-1]) and v['passed'] is True
                    and io.exact(v['typed_readback'],joined.validated[seq]) and p['name'] not in joined.comparisons,
                    'all original comparisons match independently recomputed typed counts')
                joined.comparisons.add(p['name']);joined.disk_bytes+=p['bytes'];number+=1;pending=None
            else:raise ValueError('Unexpected/failed/incomplete saved task journal '+tag)
        io.require(number==task['end'] and pending is None and validation is None,'slice EOF exactly after all whole returns')
        normals[task_id]={'job_id':saved['normal']['job_id'],'receipt':comp['tasks'][task_id]['receipt']}
    result=joined.finish()
    # The complete source/inode snapshot makes the nonconcurrent immutable-tree
    # premise explicit. It does not claim an adversarial atomic FS snapshot.
    inventory=plan['input_files'];names=set();file_count=byte_count=0
    for item in io.lines(inventory['path'],inventory,C.LOG_CAP):
        checkpoint();name=io.relative(item['name']);path=Path(C.MATH_ROOT)/name
        io.require(name not in names and io.stat_word(path)==item['stat'],'same exact saved file across all slices')
        names.add(name);file_count+=1;byte_count+=item['stat'][2]
    from h2_saved_inventory import walk_files
    present=set();final_traversal={}
    for path,name,saved_word in walk_files(Path(C.MATH_ROOT),checkpoint,file_cap=C.MAX_FILES,
            byte_cap=C.TREE_CAP,metrics=final_traversal):
        checkpoint();io.require(name not in present,'one final physical inventory occurrence')
        present.add(name)
    io.require(present==names and file_count==plan['tree']['files'] and byte_count==plan['tree']['bytes'],
        'complete unchanged global file coverage with no extras')
    result.update(stage_normals=normals,plan_normal=admitted['normal'],all_original_file_count=file_count,
        all_original_file_bytes=byte_count,saved_stage_archive_bytes=total_archive,
        final_inventory_traversal=final_traversal,
        inode_snapshot_scope='nonconcurrent root-owned immutable originals; SHA checked per covered file, not atomic adversarial snapshot')
    return result

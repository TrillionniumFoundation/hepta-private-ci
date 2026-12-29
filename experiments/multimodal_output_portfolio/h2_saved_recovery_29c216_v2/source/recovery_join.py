"""Hybrid global closure:30 old normal completions plus130 new saved proofs.

The per-journal semantic fold and final immutable-tree check are copied from
R1. The original CAS30 normal is never admitted as a successful completion.
"""
from pathlib import Path
import h2_saved_contract as C
import h2_saved_io as io
import recovery_contract as R
from h2_saved_completion import normal_request as old_request,admit_completion as admit_old
from recovery_requests import normal_request as new_request
from recovery_completion import admit_new_completion


def join_completed(source_root,source_sha,binding_path,binding_sha,plan,index,
                   completion_path,completion_sha,retain,journal,checkpoint):
    from h2_saved_join import Joined
    raw=io.read(completion_path,C.PLAN_CAP)
    io.require(io.pin(raw)['sha256']==completion_sha,'exact hybrid completion input bytes')
    comp=io.decode(raw,C.PLAN_CAP)
    io.require(set(comp)=={'schema','source_manifest_sha256','plan','tasks','interrupted_original_job'}
        and comp['schema']==R.NEW_SCHEMA['completions']
        and comp['source_manifest_sha256']==source_sha
        and comp['interrupted_original_job']==R.INTERRUPTED_JOB
        and set(comp['tasks'])==set(R.ALL_IDS),'complete new hybrid evidence schema')
    oldout=Path(C.NEW_ROOT)/'first_saved_readback_v1r1'
    plan_req=old_request(R.OLD_SOURCE_ROOT,R.OLD_SOURCE_SHA,R.OLD_BINDING_PATH,R.OLD_BINDING_SHA,
        'plan',oldout/'plan')
    admitted=admit_old(comp['plan'],plan_req,R.OLD_SOURCE_SHA,retain,checkpoint,'PLAN_NORMAL')
    io.require(Path(R.PLAN_PATH)==admitted['root']/'PLAN.json'
        and io.exact(io.stream_pin(R.PLAN_PATH,C.PLAN_CAP,checkpoint),R.PLAN_PIN)
        and io.exact(admitted['members']['PLAN.json'],R.PLAN_PIN)
        and io.exact({k:plan['input_files'][k] for k in ('bytes','sha256')},
            admitted['members']['INPUT_FILES.jsonl']),'actual original plan/whole inventory closure')
    joined=Joined(index,plan,journal,checkpoint);total_archive=admitted['archive_bytes']
    normals={};blob_names=sorted(index['blobs']);repeated=None
    for task in plan['tasks']:
        checkpoint();kind=task['kind'];task_id=task['id'];item=comp['tasks'][task_id]
        io.require(set(item)=={'lineage','completion'} and item['lineage']==R.lineage(task_id),
            'every completion names its exact original/recovery lineage')
        if task_id in R.REUSED_IDS:
            expected=old_request(R.OLD_SOURCE_ROOT,R.OLD_SOURCE_SHA,R.OLD_BINDING_PATH,R.OLD_BINDING_SHA,
                kind,oldout/task_id,plan_path=R.PLAN_PATH,plan_sha=R.PLAN_PIN['sha256'],task=task_id)
            saved=admit_old(item['completion'],expected,R.OLD_SOURCE_SHA,retain,checkpoint,task_id)
        else:
            expected=new_request(source_sha,binding_path,binding_sha,kind,task=task_id)
            saved=admit_new_completion(item['completion'],expected,source_sha,retain,checkpoint,task_id)
            io.require(saved['result']['lineage']==R.lineage(task_id)
                and saved['result']['original_job_restarted'] is False,'new proof does not repair an old normal')
        total_archive+=saved['archive_bytes']
        io.require(total_archive<=C.COMPLETED_REPORT_BYTES_CAP,'unchanged complete report-input cap')
        result=saved['result']
        io.require(result['complete_slice'] is True and io.exact(result['task'],task)
            and io.exact(result['actual'],task['declared']),'whole exact planned successful saved slice')
        if task_id==R.INTERRUPTED_ID:
            repeated=result['interrupted_prefix']
            io.require(repeated['old_job_id']==R.INTERRUPTED_JOB
                and repeated['prefix_is_not_a_stage_completion'] is True
                and repeated['additional_old_read_work_unknown'] is True
                and repeated['original_runtime_terminal_outcome']=='unknown',
                'complete old prefix survives without fabricated terminal success')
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
        normals[task_id]={'job_id':saved['normal']['job_id'],'lineage':item['lineage'],
            'receipt':item['completion']['receipt']}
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
    io.require(repeated is not None,'explicit interrupted-slice custody and repeated-read accounting')
    result.update(schema=R.NEW_SCHEMA['result'],stage_normals=normals,plan_normal=admitted['normal'],
        all_original_file_count=file_count,all_original_file_bytes=byte_count,
        saved_stage_archive_bytes=total_archive,final_inventory_traversal=final_traversal,
        original_normal_complete_tasks=list(R.REUSED_IDS),new_saved_proof_tasks=list(R.FRESH_IDS),
        interrupted_original_job=R.INTERRUPTED_JOB,original_terminal_outcome='unknown',
        all_original_160_normals_succeeded=False,original_job_restarted=False,
        repeated_saved_read_accounting=repeated,
        inode_snapshot_scope='same ROG root-owned nonconcurrent immutable originals; not an atomic adversarial snapshot')
    return result

"""Complete saved audit originals gate; never reruns codecs, laws or the evaluator."""
import os
from pathlib import Path
import stat
import eval_source as source
from eval_common import *

CHECK_NAMES={'source','outer_gate_reference','execution','checkpoints','initial','head8',
             'paired','schedule','namespace','content_pairing','input_accesses'}


def verify(root,admission,request_sha256,archive_sha256):
    root=Path(root)
    need(root.is_absolute() and root.resolve()==root and root.is_dir(),'Canonical existing audit directory')
    need(digest(request_sha256) and digest(archive_sha256),'Externally pinned audit request/archive')
    need(not (root/'FINALIZATION_FAILURE.private.json').exists(),'Failure override always defeats success')
    found,total={},0
    def error(e):raise e
    directories=0
    for parent,children,names in os.walk(root,followlinks=False,onerror=error):
        directories+=1
        need(directories<=192,'Complete directory budget')
        for child in children:need(stat.S_ISDIR((Path(parent)/child).lstat().st_mode),'No directory symlink')
        for name in names:
            p=Path(parent)/name;relative=p.relative_to(root).as_posix()
            need(len(found)<192,'Complete artifact file count')
            raw,row=source.read(p,128*1024**2)
            found[relative]={k:row[k] for k in ('bytes','sha256')}
            total+=len(raw);need(total<=128*1024**2,'Complete artifact byte count')
    def read(name,cap=262144):
        need(name in found and found[name]['bytes']<=cap,'Required bounded completion original')
        raw,item=source.read(root/name,cap)
        need({k:item[k] for k in ('bytes','sha256')}==found[name],'Completion original unchanged')
        return raw
    def value(name,cap=262144):return parse(read(name,cap))
    listing=value('OUTPUT_MANIFEST.json',1048576)
    need(listing['schema']=='natural-model-law-driver-output-files-v2'
         and listing['all_existing_directory_files_hashed'] is True
         and listing['all_attempts_complete_and_unchanged'] is True
         and listing['absent_write_attempts']==[] and listing['create_only'] is True
         and listing['private_originals'] is True
         and listing['excludes_this_manifest_and_later_completion_marker'] is True
         and listing['completion_marker']=='TERMINAL.private.json'
         and listing['failure_override']=='FINALIZATION_FAILURE.private.json','Complete original retainer manifest')
    wanted=set(found)-{'OUTPUT_MANIFEST.json','TERMINAL.private.json'}
    need(set(listing['files'])==wanted and type(listing['actual_files']) is int
         and listing['actual_files']==len(wanted) and type(listing['actual_bytes']) is int
         and listing['actual_bytes']==sum(found[n]['bytes'] for n in wanted),'Every retained file indexed once')
    for name,row in listing['files'].items():
        need(set(row)=={'bytes','sha256','write_status','write_attempt'}
             and {k:row[k] for k in ('bytes','sha256')}==found[name]
             and row['write_status']=='complete'
             and row['write_attempt']==dict(intended=found[name],created=True,durability_confirmed=True),
             'Original registered successful write and full current bytes')
    expected={'source/'+n for n in admission['originals']}|{
        'REQUEST.original.json','originals/scientific.zip','originals/configuration.json',
        'originals/build_receipt.json','originals/native_precollect_gate.json',
        'SOURCE_BEFORE.json','SOURCE_AFTER.json','INPUTS_BEFORE.json','INPUTS_AFTER.json',
        'bank/ADMISSION.json','bank/POSTCHECK.json','RESULT.private.json',
        'OUTPUT_MANIFEST.json','TERMINAL.private.json','pairing/QUALITY_CACHE.json','pairing/RESULT.json'}
    expected|={'checks/'+n+'.json' for n in CHECK_NAMES}
    for label in LABELS:
        expected.add('pairing/'+label+'/MATRICES.json')
        expected|={'pairing/'+label+'/context_%02d.leaves.json'%i for i in CONTEXTS}
    need(set(found)==expected and len(found)==len(admission['originals'])+45,
         'Exact complete successful new audit namespace')
    for name,raw in admission['originals'].items():
        need(read('source/'+name,262144)==raw,'All original frozen source bytes retained')
    need(sha(read('REQUEST.original.json',65536))==request_sha256
         and found['originals/scientific.zip']['sha256']==archive_sha256,
         'Independent external request and whole upstream ZIP identities')
    request=value('REQUEST.original.json',65536)
    for key,name in (('archive','scientific.zip'),('configuration','configuration.json'),
                     ('build_receipt','build_receipt.json'),('native_precollect_gate','native_precollect_gate.json')):
        need({k:request[key][k] for k in ('bytes','sha256')}==found['originals/'+name],
             'Every retained whole input matches the externally pinned request')
    for kind in ('SOURCE','INPUTS'):
        before=value(kind+'_BEFORE.json')
        after=value(kind+'_AFTER.json')
        need(set(after)=={'complete','observations'} and after['complete'] is True
             and canonical(after['observations'])==canonical(before),'Complete before/after identities')
    before=value('SOURCE_BEFORE.json')
    need(set(before)==set(admission['originals'])
         and all({k:before[n][k] for k in ('bytes','sha256')}==
                 dict(bytes=len(raw),sha256=sha(raw)) for n,raw in admission['originals'].items()),
         'Source observations bind every frozen original')
    result=value('RESULT.private.json',2*1024**2)
    need(result['schema']=='fixed-checkpoint-eval-independent-audit-v1'
         and result['source_manifest_sha256']==admission['manifest_sha256']
         and result['request_sha256']==request_sha256 and result['original_archive_sha256']==archive_sha256
         and result['passed'] is False and result['completion_state']=='pending_finalization'
         and result['numerical_checks_passed'] is True and result['last_stage']=='complete'
         and result['errors']==[] and set(result['checks'])==CHECK_NAMES
         and all(result[k] is True for k in ('complete_source_postcheck','complete_input_postcheck',
                                             'full_error_capture_complete')),'New successful numerical obligations')
    for name,row in result['checks'].items():
        need(set(row)=={'original','passed'} and row['passed'] is True
             and row['original']==dict(name='checks/'+name+'.json',**found['checks/'+name+'.json']),
             'Every obligation original retained')
    terminal=value('TERMINAL.private.json',65536)
    need(terminal==dict(schema='fixed-eval-independent-complete-audit-terminal-v1',passed=True,mode=MODE,
        source_manifest_sha256=admission['manifest_sha256'],request_sha256=request_sha256,
        original_archive_sha256=archive_sha256,
        result=dict(name='RESULT.private.json',**found['RESULT.private.json']),
        output_manifest=dict(name='OUTPUT_MANIFEST.json',**found['OUTPUT_MANIFEST.json']),
        complete_private_originals=True,original_upstream_outcome_modified=False,
        output_cap_bytes=128*1024**2,output_cap_files=192,
        real_process_exit_and_native_logs_still_required=True),'Only final complete success marker')
    return dict(schema='fixed-eval-independent-completion-gate-v1',passed=True,
        files=len(found),bytes=total,source_manifest_sha256=admission['manifest_sha256'],
        request_sha256=request_sha256,original_archive_sha256=archive_sha256,
        terminal=found['TERMINAL.private.json'],all_namespace_bytes_checked=True,
        numerical_checks_reexecuted=False,codec_or_model_reexecuted=False,
        original_native_30_artifacts_rechecked=False,real_reader_exit0_and_full_stdio_still_required=True)

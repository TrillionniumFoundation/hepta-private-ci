"""Independent stdlib accounting for the future single synthetic qualification."""
import os
from pathlib import Path
import stat
import zipfile

from once_inputs import (CANDIDATE,NEW_SHA,canonical,identity,need,parse,put,read)

RAW_CAP = 160*1024**2
FILE_CAP = 512
CHILD_CAP = 128*1024**2
REJECTIONS = ('mutable_law','mutable_finite_model','unknown_action','missing_action','double_fee',
    'missing_graph','extra_graph','wrong_uncommitted_parent','changed_first_pass','legacy_complete_pass',
    'legacy_prefix','changed_tree_word','changed_checkpoint','qualification_claims_five_graphs',
    'logical_sha','trailing_stream','truncated_stream','bool_exit','invented_returncode','changed_stream',
    'changed_terminal_mass','inside_original','inside_sources','false_process_exit','failure_override',
    'pending_success_claim')


def child_source_key(name):
    prefix = CANDIDATE+'/'
    if name.startswith(prefix):
        return 'adapter/'+name[len(prefix):]
    prefix = 'ndu_natural_proposal_20261223/audit_v1/'
    if name.startswith(prefix):
        return 'auditor/'+name[len(prefix):]
    if name=='ndu_natural_model_law_20261223/law_driver_io.py':
        return 'preservation/law_driver_io.py'
    if name=='ndu_natural_phase_20261223/audit_v1/qualify_codec_tree.py':
        return 'qualification_base/qualify_codec_tree.py'
    prefix = 'ndu_natural_phase_20261223/audit_v1/'
    if name.startswith(prefix):
        return 'reader/'+name[len(prefix):]
    return 'ported_base/'+name


def inventory(root,byte_cap=RAW_CAP,file_cap=FILE_CAP,excluded=()):
    root = Path(root)
    need(root.resolve()==root and stat.S_ISDIR(root.lstat().st_mode),'Canonical inventory root')
    result,total,dirs = {},0,0
    def fail(error):
        raise error
    for parent,children,names in os.walk(root,followlinks=False,onerror=fail):
        parent = Path(parent);dirs += 1
        need(dirs<=file_cap and stat.S_ISDIR(parent.lstat().st_mode),'Bounded regular directories')
        for child in children:
            need(stat.S_ISDIR((parent/child).lstat().st_mode),'No symbolic or special directory')
        for name in names:
            path = parent/name
            relative = path.relative_to(root).as_posix()
            if relative in excluded:
                continue
            raw,_ = read(path,byte_cap)
            result[relative] = identity(raw);total += len(raw)
            need(len(result)<=file_cap and total<=byte_cap,'Complete inventory bound; no truncation')
    return dict(files=result,bytes=total,file_count=len(result))


def verify_child(root,source_words,actual_exit,timeout):
    need(type(actual_exit) is int and actual_exit==0 and timeout is False,'Actual successful child exit')
    found = inventory(root,CHILD_CAP,192)
    files = found['files']
    need('FINALIZATION_FAILURE.private.json' not in files,'No failure override')
    def doc(name,cap):
        raw,_ = read(root/name,cap)
        need(identity(raw)==files[name],'Complete saved child record')
        return parse(raw)
    terminal = doc('TERMINAL.private.json',65536)
    need(terminal['schema']=='a16-new-adapter-synthetic-qualification-terminal-v1'
         and terminal['passed'] is True and terminal['finalization_complete'] is True
         and terminal['source_manifest_sha256']==NEW_SHA
         and terminal['real_process_exit_zero_still_required'] is True
         and terminal['failure_override_must_be_absent']=='FINALIZATION_FAILURE.private.json',
         'Actual qualifier terminal contract')
    for key,name in (('content_record','QUALIFICATION_CONTENT.private.json'),
                     ('output_manifest','OUTPUT_MANIFEST.json')):
        need(terminal[key]==dict(name=name,**files[name]),'Terminal binds complete original content/manifest')
    content = doc('QUALIFICATION_CONTENT.private.json',1048576)
    need(content['schema']=='a16-new-adapter-synthetic-qualification-content-v1'
         and content['passed'] is False and content['verification_passed'] is True
         and content['finalization_pending'] is True and content['failures']==[]
         and content['source_manifest_sha256']==NEW_SHA and content['case_count']==18
         and content['all_original_outer_checkpoint_archive_runtime_attestation_mocked'] is True
         and content['actual_driver_original_admission_and_full_cli_gate_executed'] is False
         and content['actual_model_or_natural_data_used'] is False
         and content['natural_bank_or_outcomes_read'] is False
         and content['synthetic_complete_model_arithmetic'] is True
         and content['automatic_retry'] is False,'Complete18-case result and exact mock boundary')
    protocol = parse(source_words[CANDIDATE+'/QUALIFICATION_PROTOCOL.json'])
    cases = content['cases']
    need(type(cases) is list and [r['case'] for r in cases]==protocol['case_order']
         and all(r['passed'] is True for r in cases)
         and cases[-1]['expected_rejections']==26,'All predeclared cases/rejections')
    listing = doc('OUTPUT_MANIFEST.json',1048576)
    names = set(files)-{'OUTPUT_MANIFEST.json','TERMINAL.private.json'}
    need(listing['schema']=='natural-model-law-driver-output-files-v2'
         and listing['all_attempts_complete_and_unchanged'] is True
         and listing['all_existing_directory_files_hashed'] is True
         and listing['absent_write_attempts']==[] and set(listing['files'])==names
         and listing['actual_files']==len(names)
         and listing['actual_bytes']==sum(files[n]['bytes'] for n in names),
         'Full complete child namespace, not selected manifest entries')
    for name,row in listing['files'].items():
        observed = files[name]
        need({k:row[k] for k in ('bytes','sha256')}==observed
             and row['write_status']=='complete'
             and row['write_attempt']['intended']==observed
             and row['write_attempt']['created'] is True
             and row['write_attempt']['durability_confirmed'] is True,
             'Complete original write metadata and current actual words')
    expected = {'source/'+child_source_key(n) for n in source_words}
    expected |= {'SOURCE_IDENTITIES_BEFORE.json','SOURCE_IDENTITIES_AFTER.json','REQUEST.json',
        'fixtures/PROCESS_RECORD_SCHEMA.json','fixtures/COMPLETION_METADATA.json',
        'guard_originals/sentinel.bin','QUALIFICATION_CONTENT.private.json',
        'OUTPUT_MANIFEST.json','TERMINAL.private.json'}
    for n in (1,3,5):
        expected |= {f'scenario_{n}/SYNTHETIC_INPUTS.private.json.zlib',
                     f'scenario_{n}/SYNTHETIC_INPUTS_CODEC.json'}
        for i in range(n):
            expected |= {f'scenario_{n}/graphs/graph_{i:02d}/'+leaf for leaf in
                ('ORIGINAL_TREES.private.json','MATHEMATICS.private.json.zlib','BINDING.private.json')}
    expected |= {f'cases/{i:02d}.json' for i in range(18)}
    rejection_names = sorted(n for n in files if n.startswith('rejections/'))
    need(rejection_names==[f'rejections/{i:02d}_{name}.txt' for i,name in enumerate(REJECTIONS)],
         'All26 exact predeclared original rejection traces')
    expected |= set(rejection_names)
    need(len(expected)==len(files)==167 and set(files)==expected,'Exact167 complete successful qualification files')
    before,after = doc('SOURCE_IDENTITIES_BEFORE.json',262144),doc('SOURCE_IDENTITIES_AFTER.json',262144)
    need(before==after and set(before)=={child_source_key(n) for n in source_words},'All81 child source postchecks')
    for name,word in source_words.items():
        key = child_source_key(name)
        need(files['source/'+key]==identity(word)
             and {k:before[key][k] for k in ('bytes','sha256')}==identity(word),
             'Every retained original source equals its pinned pre-stage source')
    for i,row in enumerate(cases):
        need(doc(f'cases/{i:02d}.json',65536)==row,'Every complete original case receipt')
    return dict(passed=True,files=167,source_files=81,cases=18,expected_rejections=26,
        complete_outer_checkpoint_archive_runtime_is_mock=True,
        original_model_or_natural_data_executed=False,
        original_exact_manifest_checked=True,numeric_solver_results_independently_recomputed=False,
        archive_inventory=found)


def archive_all(root):
    excluded=('QUALIFICATION_ORIGINALS.private.zip','CONTROL_TERMINAL.json',
              'FINALIZATION_FAILURE.private.json','ARCHIVE_FAILURE.original.txt')
    current = inventory(root,excluded=excluded)
    raw = canonical(dict(schema='a16-once-controller-original-files-v1',**current))
    item = put(root,'CONTROL_FILE_MANIFEST.json',raw)
    to_archive = dict(current['files'])
    to_archive['CONTROL_FILE_MANIFEST.json'] = {k:item[k] for k in ('bytes','sha256')}
    need(len(to_archive)<=FILE_CAP and sum(v['bytes'] for v in to_archive.values())<=RAW_CAP,
         'Final whole archive includes its manifest within the outer bound')
    path = root/'QUALIFICATION_ORIGINALS.private.zip'
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,expected in sorted(to_archive.items()):
            word,_ = read(root/name,RAW_CAP)
            need(identity(word)==expected,'Every complete original unchanged during packaging')
            archive.writestr(name,word)
    descriptor = os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    need(path.stat().st_size<=RAW_CAP,'Complete compressed outer artifact bound')
    with zipfile.ZipFile(path,'r') as archive:
        need(len(archive.namelist())==len(set(archive.namelist()))==len(to_archive)
             and set(archive.namelist())==set(to_archive) and archive.testzip() is None,
             'Complete original archive namespace and CRC')
        for name,expected in sorted(to_archive.items()):
            need(identity(archive.read(name))==expected,'Every complete original archived word')
    for name,expected in sorted(to_archive.items()):
        need(identity(read(root/name,RAW_CAP)[0])==expected,'All current raw originals remain identical after ZIP')
    final_inventory = inventory(root,excluded=excluded)
    need(final_inventory['files']==to_archive,
         'Entire final raw namespace equals the complete archived original set')
    return dict(archive=dict(name=path.name,**identity(read(path,RAW_CAP)[0])),
        manifest=item,files=len(to_archive),raw_bytes=sum(v['bytes'] for v in to_archive.values()),
        complete_CRC_and_every_member_SHA_checked=True,archive_fd_fsync_completed=True,
        entire_final_raw_namespace_reenumerated=True,
        input_directory_originals_retained=True,native_outer_process_logs_retained_separately=True)

"""Bind three immutable actual archives, original normal and four child receipts."""
from pathlib import PurePosixPath
from reader_io import require, decode, exact, pin, tool_object
from saved_tools import public

MF='aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe'
RUN='db784932479fdf313a662c68cb30c6114c38f9f06b9989fbea4f117f86718f2a'
JOB='1a2b9edeecc-49c7-1bbb'
ROOT='/home/qian-qi/work/ndu-hard-lower-paired-29c21622-20261227-v2'
OUTPUT=ROOT+'/first_paired_v1'
ARCHIVES={
 'control':{'path':OUTPUT+'/CONTROL.original.zip','bytes':2639403,'sha256':'f4426396c69cba022613ba689aa7e9369a313da849288eeae190c411abb518e1'},
 'joint':{'path':OUTPUT+'/joint_readback/joint.original.zip','bytes':328893097,'sha256':'cadb0fb079e7babef9677a148de371f3a73884b41a8e0c8a80cdec18ef064f54'},
 'direct':{'path':OUTPUT+'/direct_readback/direct.original.zip','bytes':134623594,'sha256':'19820cbc436662f72eb98ba463afd0000370ffc3ea10b07c868be5a9687b342b'}}

def object_from(archive,name):return decode(archive.member(name,32<<20))
def member_pin(archive,name):return {k:archive.inventory[name][k] for k in ('bytes','sha256')}

def verify_source(archive,observe):
    raw=archive.member('frozen_source/SOURCE_MANIFEST.json',32<<20)
    require(pin(raw)=={'bytes':30694,'sha256':MF},'fixed paired V2 source manifest')
    manifest=decode(raw);require(type(manifest['files']) is dict and len(manifest['files'])==186,'exact186 plus manifest original source closure')
    files={'SOURCE_MANIFEST.json':pin(raw)}
    for name,wanted in manifest['files'].items():
        path=PurePosixPath(name)
        require(not path.is_absolute() and '..' not in path.parts and path.as_posix()==name,'confined frozen source member')
        actual=member_pin(archive,'frozen_source/'+name)
        require(exact(actual,wanted),'whole original source bytes for '+name);files[name]=actual
    require({name[len('frozen_source/'):] for name in archive.inventory if name.startswith('frozen_source/')}==set(files),
            'no missing or additional frozen executable source')
    expected={'manifest':pin(raw),'files':files,'total_bytes':sum(p['bytes'] for p in files.values())}
    require(exact(object_from(archive,'SOURCE_BEFORE.json'),expected)
            and exact(object_from(archive,'SOURCE_AFTER.json'),expected),'all187 full sources before/after exactly unchanged')
    observe({'kind':'complete_actual_source_identity','archive':archive.binding,'source':expected})
    return expected

def verify_entry_controls(request_raw,start_raw,streams,receipt_raw,control,observe):
    request=tool_object(request_raw);start=tool_object(start_raw);receipt=decode(receipt_raw)
    args=['-I','-B','-u',ROOT+'/source_package/source/run_pair.py','--root',ROOT+'/source_package',
          '--source-sha',MF,'--binding',ROOT+'/controls/ROOT_RUN_BINDING.json','--binding-sha',RUN,'--output',OUTPUT]
    expected={'args':args,'cpu_quota_percent':100,'cwd':ROOT,'executable':'/usr/bin/python3.14','host':'rog',
              'idempotency_key':'ndu-hard-lower-paired-first-29c21622-20261227-v2',
              'memory_max_bytes':3221225472,'nice':15,'timeout_seconds':3800}
    require(exact(request,expected),'exact original sole paired normal request')
    require(start['job']['id']==JOB and start['reused'] is False and start['launch']['ok'] is True
            and start['local_record_pending'] is False and start['job']['launch_error'] is None
            and start['job']['launch_state']=='launched','original single actual launched normal')
    for name in ('args','cwd','executable','host','idempotency_key'):
        require(exact(start['job'][name],request[name]),'original START request identity '+name)
    root_binding=control.member('ROOT_RUN_BINDING.original.json',32<<20)
    require(pin(root_binding)['sha256']==RUN,'actual original run authorization bytes')
    binding=decode(root_binding)
    require(binding['output_root']==OUTPUT,'actual unique scientific output root')
    review=control.member('ROOT_SOURCE_REVIEW.original.json',32<<20)
    require(exact(pin(review),{k:binding['publication']['root_review'][k] for k in ('bytes','sha256')}),
            'original full source review authorization binding')
    require(receipt['schema']=='ndu.mm4.hard-lower.paired-receipt.v1' and receipt['passed'] is True
            and receipt['run_identity']==RUN and receipt['source_manifest_sha256']==MF
            and receipt['original_error'] is None and receipt['cleanup_errors']==[]
            and receipt['no_scientific_retry'] is True and receipt['normal_exit_zero_requires_all_archives'] is True
            and receipt['negative_gain_does_not_make_execution_fail'] is True,'original final receipt, no hidden cleanup failure')
    require(exact(receipt['control_archive'],ARCHIVES['control']) and set(receipt['arm_archives'])=={'joint','direct'},
            'receipt binds all three actual full archives')
    for arm in ('joint','direct'):
        require(receipt['arm_archives'][arm]['completed_arm_admission'] is True
                and exact(receipt['arm_archives'][arm]['reported_archive'],ARCHIVES[arm]),'all original science archives admitted')
    stdout=decode(streams['stdout'])
    require(stdout['passed'] is True and stdout['output']==OUTPUT and stdout['error'] is None
            and stdout['cleanup_errors']==[] and exact(stdout['arm_archives'],receipt['arm_archives']),
            'full original normal stdout agrees with exact receipt')
    paired=object_from(control,'RESULT.before_archive.json')
    require(paired['schema']=='ndu.mm4.hard-lower.paired-result.v1' and paired['passed'] is True
            and paired['source_manifest_sha256']==MF and paired['run_identity']==RUN
            and paired['original_error'] is None and paired['cleanup_errors']==[] and paired['not_started_arms']==[]
            and paired['N7_or_holdout_access'] is False and paired['automatic_adoption'] is False,
            'original before-archive paired result kept separate from final archive receipt')
    require(exact(paired['paired_comparison'],object_from(control,'PAIR_COMPARISON.json')),'original paired report join')
    observe({'kind':'original_normal_and_receipt_join','receipt':receipt,'paired_result':paired,
             'request':pin(request_raw),'start':pin(start_raw)})
    return paired

def verify_child(control,arm,kind,paired,observe):
    prefix=arm+'_'+kind
    child=object_from(control,prefix+'.CONTROL.json');request=object_from(control,prefix+'.REQUEST.json')
    start=object_from(control,prefix+'.START.json')
    require(child['schema']=='ndu.mm4.hard-lower.child-control.v1' and child['arm']==arm and child['kind']==kind
            and child['source_manifest_sha256']==MF and child['run_identity']==RUN
            and child['passed'] is True and child['returncode']==0 and child['timed_out'] is False
            and child['launch_error'] is None and child['errors']==[] and child['complete_streams'] is True
            and child['no_retry'] is True,'complete actual child terminal')
    require(exact(child['request'],request) and request['retry'] is False and request['arm']==arm
            and request['kind']==kind and request['source_manifest_sha256']==MF and request['run_identity']==RUN
            and request['output_root']==child['output_root'],'child complete original request identity')
    require(start['started'] is True and start['pid']==child['pid'] and start['run_identity']==RUN
            and start['arm']==arm and start['kind']==kind,'actual child START and PID identity')
    raw_streams={}
    for name in ('stdout','stderr'):
        raw=control.member(prefix+'.'+name+'.original',32<<20);raw_streams[name]=raw;s=child['streams'][name]
        require(exact(pin(raw),{k:s['file'][k] for k in ('bytes','sha256')})
                and s['seen']==s['stored']==len(raw) and s['eof'] is True and s['truncated'] is False,
                'whole original child '+name+' bytes/EOF')
    require(raw_streams['stderr']==b'','zero successful original child stderr')
    require(exact(child,paired['arms'][arm][kind if kind=='math' else 'reader']),
            'paired supervisor keeps complete original child control')
    observe({'kind':'complete_child_control','arm':arm,'stage':kind,'original':child,
             'stream_pins':{k:pin(v) for k,v in raw_streams.items()}})
    return child,raw_streams

def verify_arm_controls(control,archive,arm,paired,source,observe):
    math_control,_=verify_child(control,arm,'math',paired,observe)
    reader_control,_=verify_child(control,arm,'readback',paired,observe)
    process=object_from(archive,'PROCESS.json');result=object_from(archive,'RESULT.json')
    require(process['schema']=='ndu.mm4.hard-lower.arm-process.v1' and process['math_passed'] is True
            and process['arm']==arm and process['source_manifest_sha256']==MF and process['run_identity']==RUN
            and process['primary_error'] is None and process['cleanup_errors']==[] and process['no_retry'] is True,
            'original math PROCESS remains genuine completed success')
    require(exact(result,object_from(control,arm+'.RESULT.original.json')),'CONTROL includes exact actual math RESULT')
    for name in (arm+'.READBACK_RESULT.original.json',arm+'.READBACK_RETURN.unadmitted.original.json'):
        raw=control.member(name,32<<20);report=decode(raw)
        require(report['schema']=='ndu.mm4.hard-lower.arm-readback.v1' and report['passed'] is True
                and report['math_passed'] is True and report['arm']==arm and report['run_identity']==RUN
                and report['source_manifest_sha256']==MF and report['all_typed_graphs_validated'] is True
                and report['whole_archive_readback'] is True and report['cleanup_errors']==[]
                and report['readback_error'] is None and report['original_math_primary_error'] is None
                and report['new_scientific_or_target_source_calls']==0,'full producer saved-data readback return')
        require(exact(report['archive'],ARCHIVES[arm]),'original readback full archive pin')
        for member,wanted in report['files'].items():require(exact(member_pin(archive,member),wanted),'every saved readback selected file pin')
        require(exact(report['whole_readback']['index'],member_pin(archive,'evidence/INDEX.json')),
                'original complete retained index binds science archive')
        source_report=paired['arms'][arm]['readback' if name.endswith('READBACK_RESULT.original.json') else 'readback_return_unadmitted']
        require(exact(report,source_report),'unadmitted original kept and actual admitted same bytes')
    require(exact(process['retention']['index'],{'name':'INDEX.json',**member_pin(archive,'evidence/INDEX.json')})
            and exact(process['retention']['counts'],object_from(archive,'evidence/INDEX.json')['counts']),
            'PROCESS retention final index/count identity')
    # Direct receives only the completed Joint definition and its readback proof.
    if arm=='direct':
        require(archive.member('JOINT_DEFINITION_RECEIVED.original.json',32<<20)
                ==control_joint_export(control,paired),'Direct receives exact frozen definition, never updated Joint weights')
        require(archive.member('JOINT_READBACK_RECEIVED.original.json',32<<20)
                ==control.member('joint.READBACK_RESULT.original.json',32<<20),'Direct original Joint readback admission')
    observe({'kind':'actual_arm_process_archive_join','arm':arm,'process':process,'result_pin':member_pin(archive,'RESULT.json')})
    return report

_JOINT_EXPORT=None
def set_joint_export(raw):
    global _JOINT_EXPORT
    require(_JOINT_EXPORT is None and type(raw) is bytes,'one exact supplied Joint definition body')
    _JOINT_EXPORT=raw

def control_joint_export(control,paired):
    require(_JOINT_EXPORT is not None,'actual original Joint archive read before Direct join')
    wanted=paired['arms']['joint']['readback']['files']['FROZEN_LOWER_EXPORT.json']
    require(exact(pin(_JOINT_EXPORT),wanted),'complete original frozen lower definition pin')
    return _JOINT_EXPORT

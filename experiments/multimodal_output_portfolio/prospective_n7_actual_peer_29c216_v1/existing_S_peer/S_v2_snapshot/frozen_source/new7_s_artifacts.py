"""Complete successful normal, frozen source, environment and both S archives."""
from pathlib import Path
from new7_s_common import *
from pp_io import normal
from mm4_archive import verify_archive
from n7_artifacts import argument,require_success_archive


def admit(binding,sha):
    fields={'root','job_id','normal_originals','result','receipt','science_archive','control_archive'}
    if type(binding) is not dict or set(binding)!=fields:
        raise ValueError('Complete actual newS normal and both archive binding')
    root=ROOT/SPEC['output']
    if binding['root']!=str(root):
        raise ValueError('Exact original fixed newS output')
    norm=normal(binding['normal_originals'],expected_job=binding['job_id'],expected_key=SPEC['key'])
    request=norm['request'];args=request['args']
    if (request['host']!='rog' or request['executable']!='/usr/bin/python3.14'
            or args[:3]!=['-I','-B',str(SOURCE/'run_new7_score.py')]
            or argument(args,'--stage')!='S' or argument(args,'--source-sha')!=sha
            or argument(args,'--output')!=str(root)
            or request['cpu_quota_percent']!=100
            or request['memory_max_bytes']!=SPEC['normal_memory_max_bytes']
            or request['timeout_seconds']!=SPEC['normal_seconds']):
        raise ValueError('Exact independently frozen normal source, resource ceiling and once key')
    paths={'result':root/'science/RESULT.json','receipt':root/'ARTIFACT_RECEIPT.json',
        'science_archive':root/'science.original.zip','control_archive':root/'control.original.zip'}
    for key,path in paths.items():
        cap=(SPEC['science_archive_bytes'] if key=='science_archive'
             else SPEC['control_archive_bytes'] if key=='control_archive' else 16<<20)
        if binding[key]['path']!=str(path) or record(path,cap)!={k:binding[key][k] for k in ('bytes','sha256')}:
            raise ValueError('Every full original product '+key)
    receipt=parse(external(binding['receipt'],16<<20))
    if (receipt['schema']!='ndu.new7.S.actual-artifact-receipt.v1' or receipt['stage']!='S'
            or receipt['passed'] is not True or receipt['error'] is not None
            or receipt['finalization_errors'] or receipt['source_manifest_sha256']!=sha
            or receipt['generation_source_manifest_sha256']!=GR_SHA):
        raise ValueError('Whole actual stage succeeded including finalization')
    archives={}
    for key,folder,cap in [('science_archive','science',SPEC['science_archive_bytes']),
            ('control_archive','control',SPEC['control_archive_bytes'])]:
        value=require_success_archive(receipt[key])
        if value['archive_record']!={k:binding[key][k] for k in ('bytes','sha256')}:
            raise ValueError('The final receipt and archive pin differ')
        archives[key]=verify_archive(root/folder,root/(folder+'.original.zip'),value['archive_record'],cap)
    current=source_state(sha)
    if parse(read(root/'control/SOURCE_STATE_AFTER.json',1<<20))!={
            'source_manifest_sha256':sha,'state':current,'unchanged':True}:
        raise ValueError('The complete own/G-R/original source closure is unchanged')
    if manifest(root/'control/source','SOURCE_MANIFEST.json',sha)!=current['own']:
        raise ValueError('Exact whole preserved S source')
    process=parse(read(root/'science/PROCESS.json',1<<20))
    if (process['passed'] is not True or process['error'] is not None
            or process['finalization_errors'] or process['saved_readback_passed'] is not True):
        raise ValueError('Actual successful process and complete saved-scoring readback')
    pubraw=read(root/'control/PUBLICATION.original.json',1<<20)
    inpraw=read(root/'control/INPUT_BINDING.original.json',1<<20)
    if (argument(args,'--publication-sha')!=identity(pubraw)['sha256']
            or argument(args,'--input-sha')!=identity(inpraw)['sha256']):
        raise ValueError('Normal actually bound the immutable publication/input bytes')
    pub=parse(pubraw);inp=parse(inpraw);reg,_=registration()
    from new7_s_admission import validate_publication
    qual,review=validate_publication(pub,inp,sha=sha,
        commit=argument(args,'--published-commit'),reg=reg)
    if (read(root/'control/SOURCE_REVIEW.original',1<<20)!=review
            or parse(read(root/'control/SOURCE_QUALIFICATION_RETURN.json',1<<20))!=project(qual)):
        raise ValueError('Actual complete source review and qualification copies')
    result=parse(external(binding['result'],16<<20))
    if (result['schema']!='ndu.new7.S.actual-stage-result.v1' or result['passed'] is not True
            or result['source_manifest_sha256']!=sha
            or result['generation_source_manifest_sha256']!=GR_SHA
            or result['registration_identity']!=digest(reg)
            or result['study']['named_calls']!=2673 or len(result['study']['phases'])!=16
            or result['study']['matrix']!=project(matrix())
            or result['study']['new_native_LINEARIZE']!=28
            or result['study']['native_original_callbacks']!=161
            or result['saved_scoring_readback']['passed'] is not True
            or result['saved_scoring_readback']['named_calls']!=2673):
        raise ValueError('Full actual fixed scoring and saved-return verification')
    if parse(read(root/'control/SAVED_SCORING_READBACK_RETURN.json',16<<20))!=result['saved_scoring_readback']:
        raise ValueError('Same complete readback in control and result')
    for name in ('ENVIRONMENT_PREFLIGHT_RETURN.json','ENVIRONMENT_BEFORE_RETURN.json',
                 'ENVIRONMENT_AFTER_RETURN.json','IMPORTED_SOURCES.json'):
        parse(read(root/'control'/name,4<<20))
    return result,{'normal':norm,'archives':archives,'receipt':receipt,
        'source_after':current,'input':inp,'publication':pub,
        'whole_source_environment_normal_and_both_archives_verified':True}

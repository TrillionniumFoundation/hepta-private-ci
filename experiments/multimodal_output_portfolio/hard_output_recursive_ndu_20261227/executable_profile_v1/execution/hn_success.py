"""Stdlib-only saved-success gate shared verbatim by child and supervisor."""
import json
from pathlib import Path
from actor72_io import read, record
from hn_contract import PROFILE, ROLE, RESOURCES, FD, CLAIMS, EXPECTED_CAPTURES, EXPECTED_FRAMES


def validate(science, source_sha, commit, files):
    science=Path(science)
    def get(name): return json.loads(read(science/name,16<<20))
    result,process,readback,counts,close=(get(n) for n in (
        'RESULT.json','PROCESS.json','COMPLETE_TYPED_READBACK.json','ACTUAL_COUNTS.json','CLOSE_RETURN.original.json'))
    if (result['schema']!=PROFILE+':result' or result['passed'] is not True or result['role']!=ROLE
            or result['source_manifest_sha256']!=source_sha or result['published_commit']!=commit
            or result['claims']!=CLAIMS or result['FD_contract']!=FD
            or result['kernel_file']!=record(science/'KERNEL_SUMMARY.json',16<<20)
            or result['complete_readback_file']!=record(science/'COMPLETE_TYPED_READBACK.json',16<<20)):
        raise ValueError('Complete fixed-profile original result')
    if (process['status']!='PASSED' or process['error'] is not None or process['finalization_errors']!=[]
            or process['scientific_return_received'] is not True
            or not all(v is True for v in process['setup'].values())
            or not 0<=process['work_wall_seconds']<RESOURCES['work_seconds']):
        raise ValueError('Complete scientific process, work budget and finalization')
    if (readback['passed'] is not True or readback['captures_read']!=EXPECTED_CAPTURES
            or readback['events_read']!=2 or readback['frames']!=EXPECTED_FRAMES
            or readback['new_linearize']!=100 or readback['new_VJP']!=20
            or readback['native_commands']!=122 or readback['baseline_parameter_bar_words']!=72
            or readback['new_scientific_calls_in_readback']!=0):
        raise ValueError('Full actual saved requests/returns and native chain')
    if (counts['recorded_count']!=EXPECTED_CAPTURES or counts['durable_count']!=EXPECTED_CAPTURES
            or counts['observed_callbacks']!=readback['callback_counts']
            or counts['recorded_callbacks']!=readback['callback_counts']
            or counts['pending_calls'] or counts['failed'] is not False
            or counts['recorded_capture_names']!=counts['durable_capture_names']):
        raise ValueError('Actual arrivals, recorded frames and durable frontier converge')
    if (close['status']!='ACKNOWLEDGED_COMPLETE' or close['error'] is not None
            or close['storage_failed'] is not False or close['frontier']['durable_frames']!=EXPECTED_FRAMES
            or close['pending_capture_names'] or close['pending_content_records']
            or close['failed_frames_recorded'] or close['failed_frames_durable']):
        raise ValueError('Complete durable group close')
    kernel=get('KERNEL_SUMMARY.json')
    if (kernel['parameter_bar_words']!=72 or kernel['passed'] is not True
            or len(kernel['FD'])!=2 or any(not all(row[k] is True for k in
                   ('finite','nonzero_signal','within_frozen_tolerance')) for row in kernel['FD'])
            or kernel['new_linearize']!=100 or kernel['new_VJP']!=20
            or kernel['parameter_updates']!=0 or kernel['original_G_status']!='FAILED'):
        raise ValueError('Fixed two-direction and original-status scientific contract')
    if get('SOURCE_AFTER.json')!={'files':files,'unchanged':True}:
        raise ValueError('Complete original source words before and after')
    if get('ENVIRONMENT_AFTER.json')['all_before_files_unchanged'] is not True:
        raise ValueError('Original imported numerical environment unchanged')
    return {'passed':True,'role':ROLE,'parameter_bar_words':72,'new_linearize':100,'new_VJP':20,
            'fixed_directions':2,'captures':EXPECTED_CAPTURES,'frames':EXPECTED_FRAMES,
            'original_G_status':'FAILED','parameter_updates':0,
            'native_numeric_only_no_runtime_authority':True}

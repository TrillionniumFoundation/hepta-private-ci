"""Fixed seven-video operator preparation; no acquisition runs on import."""
from fractions import Fraction
import hashlib
import json

PROFILE = 'ndu.modal4.prospective-window-producer.v2r-native-link1'
EPISODES = ('P17_01','P17_02','P17_03','P17_04','P37_101','P37_102','P37_103')
PARTICIPANTS = ('P17',)*4 + ('P37',)*3
WEIGHTS = (Fraction(1,8),)*4 + (Fraction(1,6),)*3
SPLITS = {'ar_train':'train', 'ar_val':'validation'}
WINDOW_RULE = 'earliest_legal_action_centered_one_second_all_seven_no_replacement_v2'
SOURCE_REUSE = {'window_commit':'2d8e6e5cf45015a10f863017a2c2326cb463ebae',
    'successful_range_manifest':'c36ab08aa3a11c1f9751ec9f7b220ea3060e5c8ff040fd5bc2cf88257c4b9d22',
    'encoder_recovery_commit':'201f25288362cef2a6ec49e26c77b6c68ea84289'}
EXPOSURE = {'whole_annotation_CSV_historically_read':True,
    'new_operator_annotation_and_media_reads_reported':True,
    'global_historical_target_use':'UNKNOWN', 'foundation_pretraining_overlap':'UNKNOWN',
    'never_label_read_claim':False, 'population_IID_claim':False,
    'participant_clusters':2, 'videos':7,
    'P18_P31_development_not_relabelled_as_old_P25_P30':True,
    'new_checkpoint_and_modes_frozen_before_selection':True}
LIMITS = {'select':{'seconds':180,'raw_bytes':32<<20,'archive_bytes':32<<20},
    'head':{'seconds':180,'raw_bytes':8<<20,'archive_bytes':8<<20},
    'window':{'seconds':1500,'raw_bytes':256<<20,'archive_bytes':256<<20},
    'collect':{'seconds':600,'raw_bytes':16<<20,'archive_bytes':16<<20}}


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),
        ensure_ascii=True,allow_nan=False).encode('ascii')).hexdigest()


def sha(value):
    if type(value) is not str or len(value)!=64 or any(c not in '0123456789abcdef' for c in value):
        raise ValueError('Complete SHA256, no placeholder')
    return value


def inventory(value):
    if (value.get('schema')!='ndu.modal4.prospective-seven-metadata-projection.v1'
            or value.get('never_labels_read_claim') is not False
            or value.get('whole_annotation_CSV_previous_access') is not True
            or value.get('population_IID_claim') is not False):
        raise ValueError('The unchanged identity-only prospective inventory')
    rows=value['rows']
    if (type(rows) is not list or len(rows)!=7
            or tuple(r['episode_id'] for r in rows)!=EPISODES
            or tuple(r['participant_id'] for r in rows)!=PARTICIPANTS):
        raise ValueError('All four P17 and three P37 videos in frozen order')
    for r in rows:
        if (r['public_split'] not in SPLITS or r['resolution_word']!='1920x1080'
                or not r['source_url'].startswith('https://data.bris.ac.uk/datasets/')
                or r['whole_media_sha256'] is not None
                or r['all_history_unexposed_proved'] is not False):
            raise ValueError('Original metadata and its explicit historical limitations')
    return rows


def freeze(value):
    if (type(value) is not dict or set(value)!={'value','identity'}
            or digest(value['value'])!=value['identity']):
        raise ValueError('Actual immutable checkpoint and arm freeze')
    v=value['value']
    if (tuple(v['reserved_episodes'])!=EPISODES or tuple(v['reserved_participants'])!=PARTICIPANTS
            or tuple(v['development_episodes'])!=('P18_08','P31_06')
            or tuple(v['development_ordinals'])!=(2,3)
            or len(v['arms'])!=4 or v['test_data_available_or_admitted'] is not False
            or v['new_target_release_requires_all7_all4arm_payload_readback'] is not True):
        raise ValueError('Only the actual later development checkpoint; no test-side choice')
    for item in (v['checkpoint'],v['actual_stage_B']['result'],v['actual_stage_A']['result']):
        sha(item['sha256'])
        if type(item['bytes']) is not int or item['bytes']<=0:
            raise ValueError('Positive complete actual artifact pin')
    return value

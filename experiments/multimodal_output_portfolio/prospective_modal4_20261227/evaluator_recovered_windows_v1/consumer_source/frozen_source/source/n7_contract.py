"""Finite N7 G/R/S contract. Limits are not measured runtime claims."""
from pathlib import Path

PROFILE='ndu.modal4.prospective-evaluator.cpu-recovered-windows.v1'
ROOT='/home/qian-qi/work/ndu-modal4-prospective-evaluator-29c21622-cpu-recovered-windows-v1'
WINDOW_SOURCE='afc89ebf1ae501a0c40b4511f447f6c080801fa7907629ef1c0c566e2a632003'
WINDOW_RECOVERY_SOURCE='ce2abc2d1b6a965cf6029eb82c3f794351eb5fc0beca927f2de7a55e98dd3dcf'
BRIDGE_SOURCE='9e46e4fb0b15e9150cf598ce8e18d146ac605640be5c581b4f5fb689ac55f268'
B2_SOURCE='128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0'
PYTHON='/usr/bin/python3.14'
STAGES={
 'G':{'output':'first_generation_q1','normal_key':'ndu-prospective-n7-generation-first-29c21622-cpu-recovered-windows-v1',
      'work_seconds':1800,'child_wait_seconds':2160,'normal_seconds':2400,
      'cpu_seconds':[2040,2100],'science_archive_bytes':8<<30,'minimum_free_bytes':20<<30},
 'R':{'output':'first_generation_readback_q1','normal_key':'ndu-prospective-n7-readback-first-29c21622-cpu-recovered-windows-v1',
      'work_seconds':1800,'child_wait_seconds':2160,'normal_seconds':2400,
      'cpu_seconds':[2040,2100],'science_archive_bytes':256<<20,'minimum_free_bytes':1<<30},
 'T':{'output':'first_target_install_q1','normal_key':'ndu-prospective-n7-target-install-first-29c21622-cpu-recovered-windows-v1',
      'work_seconds':180,'child_wait_seconds':360,'normal_seconds':480,
      'cpu_seconds':[240,300],'science_archive_bytes':16<<20,'minimum_free_bytes':128<<20},
 'S':{'output':'first_scoring_q1','normal_key':'ndu-prospective-n7-scoring-first-29c21622-cpu-recovered-windows-v1',
      'work_seconds':1200,'child_wait_seconds':1560,'normal_seconds':1800,
      'cpu_seconds':[1440,1500],'science_archive_bytes':4<<30,'minimum_free_bytes':10<<30}}
ADDRESS_SPACE=2<<30
CONTROL_ARCHIVE=64<<20
STREAM_CAP=2<<20
PUBLIC_PIN_KEYS={'path','bytes','sha256'}


def stage_root(stage):
    if stage not in STAGES:raise ValueError('Only G, independent R, operator T, post-release S')
    return Path(ROOT)/STAGES[stage]['output']


def actual_matrix(freeze):
    from pe_contract import declared_matrix,validate_arms
    original=declared_matrix(validate_arms(tuple(freeze['value']['arms'])))
    return dict(original,
        G_named=original['public_read_and_promotion_named']+original['generation_named'],
        G_phases=35,R_new_numerical_calls=0,
        S_named=77+original['score_named_excluding_release'],S_phases=30,
        target_descriptor_parse_admission_calls=21,target_payload_read_decode_calls=56,
        no_collapse_of_duplicate_frozen_arms=True,
        no_test_reselection_or_training=True,
        nominal_path_fees_not_total_enumeration_hardware_cost=True)


def input_keys(stage):
    common={'schema','stage','source_manifest_sha256','executor_manifest_sha256',
            'checkpoint_export','model_freeze_identity'}
    if stage=='G':return common|{'upstream'}
    if stage=='R':return common|{'generation'}
    if stage=='T':return common|{'generation','independent_readback','operator_packet','operator_history'}
    if stage=='S':return common|{'generation','independent_readback','target_release'}
    raise ValueError('Unknown stage')

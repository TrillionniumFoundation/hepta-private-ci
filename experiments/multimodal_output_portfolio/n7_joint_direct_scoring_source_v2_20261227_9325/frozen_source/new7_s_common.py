"""Separately frozen new7 scoring contract; imports grant no target access."""
from pathlib import Path
import sys
ROOT = Path('/home/qian-qi/work/ndu-new7-candidate-scoring-93254713-20261227-v2')
SOURCE = ROOT / 'frozen_source'
GR_ROOT = Path('/home/qian-qi/work/ndu-modal4-prospective-new-candidates-93254713-v1')
GR_SOURCE = GR_ROOT / 'source'
GR_SHA = '1c91743e3f48fd4961534c294fa283623c66abc8e0aa4207be7b9c050af0dcf0'
REGISTRATION_PIN = {'bytes':55936,'sha256':'86642ae7f35d86757553a593f8dd15680520d959af77c787dee5b956c52f1655'}
HELPER_PIN = {'bytes':22374,'sha256':'d3f3a0daddc269ee220b0c042ab568eaec7c2f65a91f4e84ea9afffb438b859b'}
PROFILE = 'ndu.new7.fixed-joint-direct-post-release-scoring.v1'
SPEC = {'output':'first_scoring_v1','key':'ndu-new7-joint-direct-scoring-93254713-v2',
    'work_seconds':3600,'normal_seconds':4200,'cpu_seconds':(3900,4000),
    'address_space_bytes':3<<30,'normal_memory_max_bytes':4<<30,
    'science_archive_bytes':4<<30,'control_archive_bytes':64<<20,
    'minimum_free_bytes':10<<30,'phase_seconds':300,'phase_raw_bytes':1536<<20}
sys.path.insert(0,str(GR_SOURCE))
import new7_common as gr
from actor72_io import read,record,identity,manifest,copy_members,write
from pp_io import parse,external
from pe_contract import EPISODES,PARTICIPANTS,digest
from mm4_public import project,save
from modal_recording import cost,Recorder
from mm4_recording import PhaseRetention
sys.path.insert(0,str(SOURCE))
import new7_score as scoring


def source_state(sha):
    own = manifest(SOURCE,'SOURCE_MANIFEST.json',sha)
    if record(SOURCE/'new7_score.py',1<<20) != HELPER_PIN:
        raise ValueError('The independently reviewed score helper is unchanged')
    return {'own':own,'generation_and_original_dependencies':gr.source_state(GR_SHA)}


def registration():
    raw = read(GR_SOURCE/'REGISTRATION.json',1<<20)
    if identity(raw) != REGISTRATION_PIN:
        raise ValueError('Exact already-frozen pre-target candidate registration')
    reg = parse(raw)
    if (reg['schema'] != 'ndu.new7.two-frozen-candidate-registration.v1'
            or reg['T_access_permitted'] is not False
            or reg['Direct_primary_static_mask'] != 15
            or reg['base_identity'] != scoring.BASE
            or reg['kernel_identity'] != scoring.KERNEL
            or set(reg['candidates']) != set(scoring.CANDIDATES)):
        raise ValueError('The existing registered candidate matrix and original frozen base')
    for name in scoring.CANDIDATES:
        row=reg['candidates'][name]
        if (row['actuator_identity'] != scoring.ACTUATORS[name]
                or row['N7_private_targets_accessed'] is not False
                or row['N7_used_for_training'] is not False
                or row['actuator_source_manifest_sha256'] != scoring.OWNER_SOURCE):
            raise ValueError('Same trained candidate, no N7 supervision')
    if reg['candidates']['joint']['critic_identity'] != scoring.JOINT_CRITIC:
        raise ValueError('Same actually trained joint critic')
    return reg,raw


def derived_cohort_binding(reg, generation):
    """Narrow string-to-int adapter; it never mutates the G/R registration."""
    original=reg['cohort_weights']
    if (type(original) is not list or len(original)!=7
            or generation['closure']['cohort_weights']!=original
            or tuple(generation['closure']['episodes'])!=EPISODES
            or tuple(generation['closure']['participants'])!=PARTICIPANTS):
        raise ValueError('Same exact originally registered seven-row context law')
    original_id=digest(original);derived=[];mapping=[]
    fields={'episode_id','participant_id','observation_identity','numerator','denominator'}
    for i,item in enumerate(original):
        denominator='8' if i<4 else '6';e=EPISODES[i]
        if (type(item) is not dict or set(item)!=fields
                or item['episode_id']!=e or item['participant_id']!=PARTICIPANTS[i]
                or type(item['numerator']) is not str or item['numerator']!='1'
                or type(item['denominator']) is not str or item['denominator']!=denominator
                or item['observation_identity']!=generation['closure']['inputs'][e]['observation_identity']
                or reg['public_rows'][i]['episode_id']!=e
                or reg['public_rows'][i]['participant_id']!=PARTICIPANTS[i]):
            raise ValueError('Canonical registered fields before any score/target source call')
        scoring._sha(item['observation_identity'])
        changed=dict(item,numerator=int(item['numerator']),denominator=int(item['denominator']))
        derived.append(changed)
        mapping.append({'ordinal':i,'original':dict(item),'derived':dict(changed)})
    if digest(original)!=original_id:
        raise ValueError('Original registration was modified')
    if len({x['observation_identity'] for x in derived})!=7:
        raise ValueError('Seven distinct actual observations')
    report={'original_registration_identity':digest(reg),
        'original_registration_file':dict(REGISTRATION_PIN),
        'original_cohort_identity':original_id,'derived_cohort_identity':digest(derived),
        'original_cohort_binding':original,'derived_cohort_binding':derived,
        'rows':mapping,'conversion':'canonical registered decimal strings to Python int',
        'source_binding_not_modified':True,'before_target_release_and_scoring':True}
    return tuple(derived),report


def matrix():
    value=scoring.declaration()
    return {'target_named':77,'score_named':2596,'total_named':2673,'phases':16,
        'target_source_reads':{'descriptors':7,'payloads':28,'decodes':28},
        'score_decode':1120,'score_visible_check':1120,'total_original_codec_decode':1148,
        'hard_bundles_scored':280,'hard_modal_payloads_scored':1120,
        'native_sessions':7,'native_LINEARIZE':28,'native_VJP':0,
        'native_original_callbacks':161,'native_wire_request_return_pairs':42,
        'target_source_retries':0,'new_generation_encoder_optimizer_DP_FD_VJP':0,
        'score_declaration':value}


def phase(root,pid,work,count,sha):
    retention=PhaseRetention(str(Path(root)/pid),phase_id=pid,kind='training',
        seconds=SPEC['phase_seconds'],raw_cap=SPEC['phase_raw_bytes'],
        source_manifest_sha256=sha,admission={'source_manifest_sha256':sha,
            'declared_work':work,'semantic_profile':PROFILE,'semantic_training_calls':0,
            'legacy_storage_kind_is_auxiliary_not_supervised_training':True})
    return retention,Recorder(work,retention.retain,max_calls=count)


def keep_complete_proof(path,value):
    """Keep one complete bounded proof and return its immutable file binding."""
    return {'path':str(Path(path)),**save(Path(path),value)}

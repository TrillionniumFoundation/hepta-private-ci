"""G/R/operator-T gates are actual artifacts; summaries cannot authorize S."""
from pathlib import Path
from pp_admission import admit_export
from pp_io import parse,external
from pe_contract import digest,EPISODES,validate_arms
from pe_prediction import verify_all_predictions
from n7_artifacts import admit_actual
from n7_contract import BRIDGE_SOURCE,actual_matrix


def checkpoint(binding,expected_identity):
    if (binding['source_manifest_sha256']!=BRIDGE_SOURCE
            or binding['staged_root']!=binding['root'] or binding['transport_receipt'] is not None):
        raise ValueError('This ROG inference uses the original admitted ROG checkpoint export')
    frozen,proof=admit_export(binding)
    if frozen['identity']!=expected_identity:raise ValueError('Same actual development model/mode freeze')
    validate_arms(tuple(frozen['value']['arms']))
    return frozen,proof


def generation(binding,freeze,**source):
    result,proof=admit_actual(binding,stage='G',**source)
    saved=result['study'];public=result['public_binding']
    if (result['model_freeze_identity']!=freeze['identity']
            or saved['model_freeze_identity']!=freeze['identity']
            or digest(saved['matrix'])!=digest(freeze['value']['matrix'])
            or saved['scientific_target_source_reads']!=0 or saved['training_DP_LP_updates_FD_VJP']!=0
            or digest(public)!=saved['public_binding_identity']
            or public['model_freeze_identity']!=freeze['identity']
            or tuple(saved['episodes'])!=EPISODES):
        raise ValueError('Original complete target-free G and exact frozen public inputs')
    observations=tuple(saved['inputs'][e]['observation_identity'] for e in EPISODES)
    if len(set(observations))!=7:raise ValueError('Seven distinct actual admitted observations')
    small={'schema':'ndu.modal4.n7.generation-admission.v2',
        'model_freeze_identity':freeze['identity'],'generation_result_identity':digest(saved),
        'generation_result':binding['result'],'generation_root':str(Path(binding['root'])/'science/generated'),
        'source_manifest_sha256':source['source_sha'],'normal':proof['normal'],
        'science_archive':binding['science_archive'],'control_archive':binding['control_archive'],
        'observation_identities':observations,'whole_normal_and_both_archives_verified':True}
    return saved,public,small,proof


def readback(binding,freeze,generation_binding,gen,genproof,**source):
    result,proof=admit_actual(binding,stage='R',**source);study=result['study']
    if (result['model_freeze_identity']!=freeze['identity']
            or proof['inputs']['generation']!=generation_binding
            or study['schema']!='ndu.modal4.n7.independent-generation-readback.v2'
            or study['passed'] is not True
            or study['generation_result']!=generation_binding['result']
            or study['generation_result_identity']!=digest(gen)
            or study['observation_identities']!=list(genproof['observation_identities'])
            or study['full_payload_readback']['all7_all4arms_complete'] is not True
            or study['full_payload_readback']['payloads_read_in_full']!=actual_matrix(freeze)['hard_payloads']
            or study['new_model_codec_target_calls']!=0):
        raise ValueError('Actual independent R of exactly the complete frozen G, before transfer')
    return study,dict(genproof,independent_readback_result=binding['result'],
        independent_readback_normal=proof['normal'],independent_readback_science_archive=binding['science_archive'],
        independent_readback_control_archive=binding['control_archive'],
        independent_full_payload_readback_passed=True),proof


def run_readback(gen,freeze,genproof):
    verified=verify_all_predictions(gen,freeze,generation_root=genproof['generation_root'],
        source_sha=genproof['source_manifest_sha256'])
    return {'schema':'ndu.modal4.n7.independent-generation-readback.v2','passed':True,
        'model_freeze_identity':freeze['identity'],'generation_result':genproof['generation_result'],
        'generation_result_identity':digest(gen),'observation_identities':genproof['observation_identities'],
        'full_payload_readback':verified,'new_model_codec_target_calls':0,
        'operator_transfer_requires_this_normal_and_both_archives':True,'automatic_target_release':False}


def target_install(binding,freeze,generation_binding,readback_binding,genproof,public,**source):
    result,proof=admit_actual(binding,stage='T',**source);study=result['study']
    if (proof['inputs']['generation']!=generation_binding
            or proof['inputs']['independent_readback']!=readback_binding
            or result['model_freeze_identity']!=freeze['identity']
            or study['schema']!='ndu.modal4.n7.target-install-result.v2' or study['passed'] is not True
            or study['model_freeze_identity']!=freeze['identity']
            or study['independent_readback_result']!=readback_binding['result']
            or study['generation_result']!=generation_binding['result']
            or study['accepted_distinct_originals']!={'descriptors':7,'payloads':28}
            or study['scientific_decode_score_model_calls']!=0
            or study['destination_full_readbacks']!=35):
        raise ValueError('Actual post-R operator installation of all35 original private files')
    release=study['release_binding']
    answer=dict(genproof,schema='ndu.modal4.n7.target-release-admission.v2',
        target_install_result=binding['result'],target_install_normal=proof['normal'],
        target_install_science_archive=binding['science_archive'],target_install_control_archive=binding['control_archive'],
        release_binding_identity=digest(release),public_binding_identity=digest(public),
        actual_operator_history=study['operator_history'],scientific_target_release_not_yet_called=True)
    require_target_release(answer,release,public)
    return release,answer,proof


def require_target_release(admission,binding,public):
    if (admission['schema']!='ndu.modal4.n7.target-release-admission.v2'
            or admission['independent_full_payload_readback_passed'] is not True
            or admission['whole_normal_and_both_archives_verified'] is not True
            or admission['release_binding_identity']!=digest(binding)
            or admission['public_binding_identity']!=digest(public)
            or admission['model_freeze_identity']!=binding['model_freeze_identity']
            or binding['model_freeze_identity']!=public['model_freeze_identity']
            or len(binding['target_rows'])!=7 or len(admission['observation_identities'])!=7):
        raise ValueError('No scientific target access without actual complete G/R/T')
    for i,(target,row) in enumerate(zip(binding['target_rows'],public['rows'])):
        if (target['episode_id']!=EPISODES[i]
                or {k:target['descriptor'][k] for k in ('bytes','sha256')}!=row['private_descriptor_commitment']
                or len(target['payloads'])!=4 or len(target['source_payload_members'])!=4):
            raise ValueError('Every released private descriptor belongs to the pre-generation public commitment')

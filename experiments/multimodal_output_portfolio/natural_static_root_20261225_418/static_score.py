"""Post-freeze original reward; old baselines are read only after new generation."""
from fractions import Fraction as F
import hashlib
from pathlib import Path
import mpmath as mp
import neural_media_codecs as codec
from memory_objective import actual_panel,mp_fraction
from static_policy import ETA,pair,from_pair,MODEL_SHA
from static_artifacts import json_read,OLD_MANIFESTS


def score(delivery,targets):
    if len(delivery.outputs)!=4 or len(targets)!=4:
        raise ValueError('Four actual frozen outputs and four post-generation reward targets')
    q=tuple(codec.quality(o.mode,o.decoded,targets[o.mode]) for o in delivery.outputs)
    reward=codec.joint_quality(q)-delivery.charge
    with mp.workdps(80):
        ce=mp.nstr(mp_fraction(reward),75)
        logmoment=mp.nstr(-ETA*mp_fraction(reward),75)
    return {'completed':True,'context_index':delivery.context,'plan':delivery.plan,
            'ce':float(ce),'ce_decimal':ce,'logmoment_decimal':logmoment,
            'reward_exact':pair(reward),'modal_quality':[float(v) for v in q],
            'qualities_exact':[pair(v) for v in q],
            'expected_fee':float(delivery.charge),'expected_fee_exact':pair(delivery.charge),
            'nonempty_text_probability':int(delivery.receipt['nonempty_text']),
            'valid_four_output_probability':int(delivery.receipt['valid_four']),
            'actual_mass_exact':['1','1']}


def panel(records):
    if len(records)!=8:
        raise ValueError('All eight contexts, including failures; no renormalization')
    good=[r for r in records if r['completed']]
    costs=[from_pair(r['expected_fee_exact']) for r in records]
    common={'completed_deliveries':len(good),'failed_deliveries':8-len(good),
            'expected_fee_exact':pair(sum(costs,F(0))/8),
            'expected_fee':float(sum(costs,F(0))/8),
            'nonempty_text_probability':sum(r.get('nonempty_text_probability',0) for r in records)/8,
            'valid_four_output_probability':sum(r.get('valid_four_output_probability',0) for r in records)/8}
    if len(good)==8:
        return {**actual_panel(records),**common}
    return {**common,'pooled_ce':None,'pooled_ce_decimal':None,'mean_conditional_ce':None,
            'contexts':records,'failed_plan_never_renormalized':True}


def align_original_baselines(old_root,split,deliveries,scores):
    """Read manifests/TREE/SCORE/PANEL only. Old payload bytes are never opened."""
    old_root=Path(old_root)
    manifest=json_read(old_root/'FILE_MANIFEST.json',OLD_MANIFESTS[split])
    reads={}
    def old(name):
        identity=manifest['files'][name]
        result=json_read(old_root/name,identity)
        reads[name]=identity
        return result
    complete=old('COMPLETE.json')
    if (complete.get('completed') is not True or complete.get('phase')!=split
            or complete['selection']['decision']['selected_name']!='memory_anchor'
            or complete['candidate_parameters']['memory_anchor']['sha256']!=MODEL_SHA):
        raise ValueError('Same selected original anchor baseline')
    copy_panel=old(split+'/input_copy_only/PANEL.json')
    contexts=range(8,16) if split=='train' else range(8)
    checks=[]
    for position,context in enumerate(contexts):
        copy_delivery=deliveries['0000'][position]
        root_delivery=deliveries['1111'][position]
        if copy_delivery is None or root_delivery is None:
            raise ValueError('Both endpoint plans must execute successfully for alignment')
        copy_score=scores['0000'][position]
        root_score=scores['1111'][position]
        tree=old(f'{split}/memory_anchor/context_{context:02d}/TREE.json')
        original=old(f'{split}/memory_anchor/context_{context:02d}/SCORE.json')
        if tree['model_parameter_sha256']!=MODEL_SHA:
            raise ValueError('Original complete root model identity differs')
        current=root_delivery.receipt['input_identity']
        expected=[current['embedding_sha256'],current['mask_sha256'],*current['memory_sha256']]
        if tree['input_identity']!=expected:
            raise ValueError('Static execution is not the same observed input')
        for mode in range(4):
            ref=tree['payloads'][mode]
            if (ref['mode']!=mode or ref['source_node']!=0 or ref['innovation']!=0
                    or root_delivery.outputs[mode].payload_identity!={k:ref[k] for k in ('bytes','sha256')}
                    or root_delivery.outputs[mode].head_identity['sha256']!=ref['head_sha256']):
                raise ValueError('New real root output/head words differ from original root')
            name=f'{split}/input_copy_only/context_{context:02d}/mode_{mode}.bin'
            if copy_delivery.outputs[mode].payload_identity!=manifest['files'][name]:
                raise ValueError('New direct-copy bytes differ from original reference')
        if (tree['leaves'][0]['cache']!=[0,1,2,3] or tree['leaves'][0]['depth']!=0
                or root_score['qualities_exact']!=original['payload_qualities_exact'][:4]
                or root_score['expected_fee_exact']!=original['leaf_fees_exact'][0]
                or root_score['reward_exact']!=original['leaf_rewards_exact'][0]):
            raise ValueError('Original root STOP quality/fee/reward alignment differs')
        physical=bytes.fromhex(tree['nodes'][0]['physical_f64_hex'])
        if hashlib.sha256(physical).hexdigest()!=root_delivery.receipt['physical_traces'][0]['final']['sha256']:
            raise ValueError('New root physical state differs from retained original')
        copy_original=copy_panel['contexts'][position]
        if any(copy_score[k]!=copy_original[k] for k in
               ('ce_decimal','logmoment_decimal','modal_quality','expected_fee_exact',
                'nonempty_text_probability','valid_four_output_probability')):
            raise ValueError('Original copy-only score/fee alignment differs')
        checks.append({'context':context,'copy_payloads':4,'root_payloads':4,'root_head_words':4,
                       'physical_state_equal':True,'exact_quality_fee_reward_equal':True})
    return {'passed':True,'split':split,'contexts':checks,'source_manifest_sha256':OLD_MANIFESTS[split],
            'metadata_read_identities':reads,'old_payload_bytes_read':0,
            'old_outputs_used_for_new_generation':False,
            'old_full_tree_work_used_as_new_execution_ledger':False}

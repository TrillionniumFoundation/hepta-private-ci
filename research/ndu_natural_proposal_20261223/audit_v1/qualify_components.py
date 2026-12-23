"""Bounded synthetic component checks; no actual bank/model/outcome is consumed."""
import copy
from fractions import Fraction as F
import hashlib
import struct

from audit_fixture_io import FixtureBundle, canonical
from control_fixture import replacements


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def adapted(bundle):
    if hasattr(bundle,'paths'):
        return bundle
    clone=FixtureBundle.__new__(FixtureBundle)
    clone.root,clone.files=bundle.root,dict(bundle.files)
    clone.paths={name:bundle.root/name for name in bundle.files}
    clone.read_names=set()
    return clone


def changed(r,bundle,name,label,update):
    value=copy.deepcopy(bundle.json(name))
    update(value)
    return adapted(bundle).overlay(r.root/'mutations'/label,name,canonical(value))


def training_checks(r,m,fixture):
    numeric,training=m['audit_proposal_numeric'],m['audit_proposal_training']
    hb,initial=fixture.head_fixture(r.root/'head_originals')
    r.check('head32_complete_metadata_and_saved_8_32_arrays',
            lambda:training.head_trajectory(hb,initial)[1])
    bad=changed(r,hb,'supervised/step_02.json','head_chain',
                lambda x:x['pre_parameter_stats'][0].update(sha256='0'*64))
    r.reject('head32_changed_pre_post_hash_chain',lambda:training.head_trajectory(bad,initial))
    bad=changed(r,hb,'supervised/step_01.json','head_Adam',
                lambda x:x['adam'].update(beta1_f32_le='00000000'))
    r.reject('head32_wrong_Adam_constant_word',lambda:training.head_trajectory(bad,initial))
    word=hb.read('moments/supervised_08_m.f32le')
    bad=hb.overlay(r.root/'mutations'/'head_moment','moments/supervised_08_m.f32le',
                   struct.pack('<f',1.0)+word[4:])
    r.reject('head_saved_moment_identity_rejection',lambda:training.head_trajectory(bad,initial))
    jb,warm=fixture.joint_fixture(r.root/'joint_originals')
    r.check('joint2_complete_19_block_F32_word_replay',lambda:training.joint_trajectory(jb,warm)[1])
    bad=changed(r,jb,'joint/step_02.json','joint_anchor',
                lambda x:x.update(old_checkpoint_sha256=warm['descriptor']['sha256']))
    r.reject('joint2_reject_wrong_uncommitted_old_checkpoint',lambda:training.joint_trajectory(bad,warm))
    r.reject('joint_update_one_wrong_word_rejected',lambda:numeric.update_block(
        struct.pack('<f',1.0),struct.pack('<f',1.0),struct.pack('<f',1.0),0.125,4))
    r.reject('zero_norm_cannot_hide_nonzero_record',lambda:numeric.close_norm(1e-300,0.0,4))
    r.reject('nonfinite_F32_scalar_rejected',lambda:numeric.f32_record('0000807f'))
    r.reject('boolean_metadata_not_integer',lambda:numeric.same(True,1,'Exact type contract'))


def qualification_checks(r,m,fixture):
    b,site,initial,reported=fixture.build_fixture(r.root/'qualification_originals')
    checker=m['audit_proposal_qualification']
    r.check('qualification_complete_8arrays_38rows_32objectives_6Adam',
            lambda:checker.verify_qualification(b,site,initial,reported))
    arrays_module=m['audit_proposal_qual_arrays']
    arrays={k:arrays_module.array(b,reported['arrays'][k],k) for k in arrays_module.ARRAYS}
    mutated=dict(arrays)
    targets=list(arrays['targets'][1]);targets[0]=66
    mutated['targets']=(arrays['targets'][0],tuple(targets))
    r.save('mutations/target_values.json',dict(original_first=65,changed_first=66,
        type='synthetic parsed target-word mutation; raw originals retained unchanged'))
    r.reject('qualification_wrong_true_token_semantics',lambda:arrays_module.represented_inputs(site,mutated))
    wrong=copy.deepcopy(site);wrong['sites']['sites'][0]['original_head_sha256']='0'*64
    r.save('mutations/scalar_provenance.json',dict(sites=wrong['sites'],
        labels_hex=[word.hex() for word in wrong['labels']],
        encoding='Explicit JSON presentation of the synthetic byte labels'))
    r.reject('qualification_scalar_original_head_hash',lambda:arrays_module.scalar_case(b,reported,wrong,arrays))
    bad=changed(r,b,'qualification/fd_00_objective_00.json','FD_recipe',lambda x:x.update(sign=1))
    r.reject('qualification_wrong_FD_perturbation_sign',
        lambda:m['audit_proposal_qual_fd'].finite_differences(bad,reported,arrays,initial))
    bad_result=copy.deepcopy(reported)
    bad_result['synthetic_adam'][0]['operations']['beta1_f32_le']='00000000'
    bad=adapted(b).overlay(r.root/'mutations'/'loss_Adam','qualification/adam_arithmetic_01.json',
                          canonical(bad_result['synthetic_adam'][0]))
    r.reject('qualification_Adam_noncanonical_scalar',lambda:checker.adam_cases(bad,bad_result))
    raw=b.read('qualification/head_inputs.f32le')
    bad=adapted(b).overlay(r.root/'mutations'/'array_size','qualification/head_inputs.f32le',raw[:-4])
    r.reject('qualification_truncated_full_array',
        lambda:arrays_module.array(bad,reported['arrays']['inputs32'],'inputs32'))


def source_checks(r,m,fixture,source_sha,core_root):
    b,config,config_raw,build,build_raw=fixture.build_fixture(r.root/'source_originals',source_sha,core_root)
    r.save_raw('source_originals/CONFIG.original.json',config_raw)
    r.save_raw('source_originals/BUILD.original.json',build_raw)
    bind=m['audit_proposal_bindings'].bind_sources
    result=r.check('all47_sources_config_embedded_envelope',lambda:bind(
        b,config_raw,build_raw,sha(build_raw),source_sha)[1])
    bad_config=copy.deepcopy(config);bad_config['independent_reader_manifest_sha256']='0'*64
    r.save('mutations/wrong_reader_config.json',bad_config)
    r.reject('source_binding_wrong_reader_closure',lambda:bind(
        b,canonical(bad_config),build_raw,sha(build_raw),source_sha))
    entry=b.read('evidence/source/ENTRY.py')
    bad=b.overlay(r.root/'mutations'/'entry','evidence/source/ENTRY.py',entry+b'# changed\n')
    r.reject('source_binding_actual_entry_byte_identity',lambda:bind(
        bad,config_raw,build_raw,sha(build_raw),source_sha))
    replacements_=fixture.identity_fixture(b,config,result)
    identity=m['audit_proposal_identity']
    patches=[(identity,key,value) for key,value in replacements_.items()]
    with replacements(patches):
        r.check('complete7field_identity_proof_synthetic295map',lambda:identity.verify_identity(b,config,result))
        bad=changed(r,b,'identity_checks.json','identity_changed_after',
            lambda x:x['after']['private_inputs']['natural-bank.zip'].update(sha256='0'*64))
        r.reject('identity_proof_changed_private_input_after',lambda:identity.verify_identity(bad,config,result))
        bad=changed(r,b,'identity_checks.json','identity_missing_namespace',
            lambda x:x['after_details']['source_second_names_seen'].pop())
        r.reject('identity_proof_missing_second_namespace_entry',lambda:identity.verify_identity(bad,config,result))
    lb,lc,lr=fixture.receipt_fixture(r.root/'prior_admission_originals',config)
    admission=m['audit_proposal_admission'].loss_admission
    r.check('complete_prior_derived_admission_schema_binding',lambda:admission(lb,lc,lr))
    bad=changed(r,lb,'evidence/loss_qualification.original.json','prior_false_collection',
        lambda x:x['complete_collection'].update(two_durable_copies_verified=False))
    newconfig=copy.deepcopy(lc)
    raw=bad.read('evidence/loss_qualification.original.json')
    newconfig['loss_qualification_input']=dict(name='loss-qualification.json',bytes=len(raw),sha256=sha(raw))
    newreport=copy.deepcopy(lr)
    newreport['external_loss_admission']['input_identity']=newconfig['loss_qualification_input']
    r.reject('prior_receipt_false_complete_collection',lambda:admission(bad,newconfig,newreport))
    r.reject('new_partition_rejects_unlisted_binary_name',
        lambda:m['audit_proposal_execution'].partition('undeclared.bin'))


def decision_checks(r,m):
    actual=m['audit_proposal_actual']
    def evaluated(mark,text,lower,failure=F(0)):
        return dict(value=dict(target_sha256=[['1'*64]*4]*8,checkpoint_sha256=mark*64),
            node_words=(b'unchanged public nodes',),nontext_words=((b'unchanged nontext',),),
            modal=(text,F(1),F(1),F(1)),failure=failure,
            endpoints=dict(lower=lower,upper=lower))
    anchor=evaluated('a',F(0),F(0),F(1))
    candidates={8:evaluated('8',F(1,2),F(2,2**32)),32:evaluated('c',F(1,4),F(3,2**32))}
    def gate(step):
        numerator=2 if step==8 else 3
        return dict(stage='supervised',accepted=True,reasons=[],
            new_minus_anchor_quantized_ce_lower=dict(n=numerator,d=2**32),
            required_unquantized_margin=dict(n=1,d=2**32),
            unquantized_ce_gain_lower=dict(n=numerator-1,d=2**32),
            modal_mean_differences=[dict(n=1,d=2 if step==8 else 4)]+[dict(n=0,d=1)]*3,
            failure_mass=dict(n=0,d=1))
    # All exact rationals must be reduced, matching the original Fraction ledger.
    def reduce_pairs(value):
        if type(value) is dict:
            if set(value)=={'n','d'}:
                q=F(value['n'],value['d'])
                return [str(q.numerator),str(q.denominator)]
            return {k:reduce_pairs(v) for k,v in value.items()}
        if type(value) is list:
            return [reduce_pairs(v) for v in value]
        return value
    expected=reduce_pairs(dict(schema='natural-proposal-fixed-first-pass-selection-v1',stage='supervised',
        anchor_checkpoint_sha256='a'*64,candidates=[dict(step=s,
        checkpoint_sha256=candidates[s]['value']['checkpoint_sha256'],gate=gate(s)) for s in (8,32)],
        selected_step=8,selected_checkpoint_sha256='8'*64,retained_anchor=False,status='selected_first_passing',
        all_fixed_candidates_scored_before_selection=True,evaluation_data_used=False))
    b=FixtureBundle(r.root/'selection_originals');b.save('selection/supervised.json',expected)
    r.check('exact_first_passing_8_before_better32',lambda:actual.select(b,anchor,candidates,'supervised'))
    equality=evaluated('e',F(1,2),F(1,2**32))
    def exact_boundary():
        result=actual.decision(anchor,equality,'supervised')
        if result['accepted'] or result['reasons']!=['strict_unquantized_ce_margin_not_met']:
            raise ValueError('Equality cannot pass the strict original CE gate')
        return result
    r.check('strict_CE_equality_boundary_rejected',exact_boundary)
    failed=evaluated('f',F(1,2),F(2,2**32),F(1,8192))
    def hard_failure():
        result=actual.decision(anchor,failed,'supervised')
        if result['accepted'] or 'required_modality_completion_failed' not in result['reasons']:
            raise ValueError('A single positive failure atom cannot pass')
        return result
    r.check('positive_completion_failure_mass_blocks',hard_failure)
    changed=copy.deepcopy(candidates[8]);changed['nontext_words']=((b'changed',),)
    r.save('mutations/nontext_byte_guard.json',dict(before='unchanged nontext',after='changed'))
    r.reject('head_selection_nontext_change_aborts',lambda:actual.decision(anchor,changed,'supervised'))
    warm=evaluated('8',F(1,2),F(0));joint=evaluated('1',F(1,2),F(2,2**32))
    joint['modal']=(F(1,2),F(999,1000),F(1),F(1))
    def joint_guard():
        result=actual.decision(warm,joint,'joint')
        if result['accepted'] or 'modal_mean_regression' not in result['reasons']:
            raise ValueError('Each modal mean must be nondecreasing')
        return result
    r.check('joint_individual_modal_regression_blocks',joint_guard)


def actual_and_sites(r,m):
    import json
    actual=m['audit_proposal_actual']
    b=FixtureBundle(r.root/'actual_mock_originals')
    plain=lambda v:json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii')
    modes=('text','image','audio','video')
    exts=('txt','png','wav','avi')
    objects=[]
    for mode in range(4):
        raw=b'' if mode==0 else ('SYNTHETIC UNDECODED '+modes[mode]).encode()
        objects.append(b.write('objects/%d/%s.%s'%(mode,sha(raw),exts[mode]),raw))
    trees,raws,site_rows,packets=[],[],[],[]
    for context in range(8,16):
        nodes=[dict(state_f32_hex=struct.pack('<16f',*([float(context+i)/32]*16)).hex(),
            policy_f32_hex=bytes(20).hex(),integer_counts=[4,3,3,3,3],remaining_refines=2 if i==0 else 1)
            for i in range(9)]
        payloads=[];lookup={}
        def payload(mode,node,sign):
            index=len(payloads)
            headsha=sha(('SYNTHETIC HEAD %d %d %d %d'%(context,mode,node,sign)).encode())
            payloads.append(dict(mode=modes[mode],decoded_valid=True,quality=['0','1'] if mode==0 else ['1','1'],
                original_file=objects[mode],head_f32_sha256=headsha))
            if mode==0:
                lookup[node,sign]=dict(context_index=context,node_index=node,sign=sign,
                    payload_index=index,state_f32_hex=nodes[node]['state_f32_hex'],original_head_sha256=headsha)
            return index
        base=[payload(mode,0,0) for mode in range(4)]
        leaves=[dict(depth=0,count=256,payload_ids=base)]
        for branch in range(8):
            mode,sign=branch//2,(-1,1)[branch%2]
            first=list(base);first[mode]=payload(mode,0,sign)
            leaves.append(dict(depth=1,count=32,payload_ids=first))
            for second in range(8):
                mode2,sign2=second//2,(-1,1)[second%2]
                terminal=list(first);terminal[mode2]=payload(mode2,branch+1,sign2)
                leaves.append(dict(depth=2,count=8,payload_ids=terminal))
        targets=[sha(('SYNTHETIC TARGET %d %d'%(context,k)).encode()) for k in range(4)]
        record=dict(policy_nodes=nodes,payloads=payloads,leaves=leaves,target_sha256=targets)
        raw=plain(record);b.write('actual/initial/tree_%02d.json'%(context-8),raw)
        trees.append(record);raws.append(raw)
        order=[(0,0),(0,-1),(0,1)]+[(i,s) for i in range(1,9) for s in (-1,1)]
        site_rows.extend(lookup[pair] for pair in order)
        label=bytes([65+context-8])
        packets.append(dict(index=context,targets=[(True,tuple(label),'valid')]+[(True,(),'mock')]*3))
    interval=dict(synthetic_interval_kernel_mock=True)
    b.save('actual/initial/interval.json',interval)
    checked=dict(context_indices=list(range(8,16)),recorded_calls=dict(phase_rows=8),
        exact_modal_quality=[['0','1']]+[['1','1']]*3,
        exact_expectations={key:['0','1'] for key in ('G','fee','reward')},
        original_endpoints=dict(lower=F(0),upper=F(0)),interval_input_sha256='1'*64,
        original_payload_names=[row['name'] for row in objects])
    node_hashes=[sha(plain([[n['state_f32_hex'],n['policy_f32_hex'],n['integer_counts'],n['remaining_refines']]
        for n in tree['policy_nodes']])) for tree in trees]
    nontext_hashes=[[p['original_file']['sha256'] for p in tree['payloads'] if p['mode']!='text'] for tree in trees]
    value=dict(schema='natural-proposal-actual-evaluation-v1',prefix='actual/initial',checkpoint_sha256='a'*64,
        context_indices=list(range(8,16)),target_sha256=[tree['target_sha256'] for tree in trees],
        tree_sha256=[sha(raw) for raw in raws],interval_canonical_sha256=sha(plain(interval)),
        interval_input_sha256='1'*64,atoms=584,total_mass=8192,failure_mass=['1','1'],
        exact_modal_quality=[['0','1']]+[['1','1']]*3,exact_joint_quality=['0','1'],
        exact_fee=['0','1'],exact_reward=['0','1'],depth_masses=[['1','4'],['1','4'],['1','2']],
        explicit_stop_mass=['1','2'],ce_interval=dict(lower=['0','1'],upper=['0','1']),
        all_text_empty=True,all_text_quality_zero=True,
        invariant_words=dict(node_sha256=node_hashes,nontext_sha256=nontext_hashes),
        scope=dict(actual_byte_hashes_and_rational_ledger_recomputed=True,
            target_quality_and_nontext_decode_authentication='separate complete artifact auditor',
            interval_enclosure_authentication='separate original-core and independent interval auditor',
            completion_is_semantic_success=False,phase_compute_in_original_fee=False))
    b.save('evaluations/initial.json',value)
    expected_sites=dict(schema='natural-proposal-frozen-text-sites-v1',checkpoint_sha256='a'*64,
        context_order=list(range(8,16)),tree_sha256=[sha(raw) for raw in raws],sites_per_context=19,
        sites=site_rows,targets_present=False,context_is_training_label_address_not_actor_input=True,
        sign_is_head_innovation_not_actor_input=True)
    b.write('sites/frozen_sites.json',plain(expected_sites))
    labels=[dict(context_index=p['index'],utf8_hex=bytes(p['targets'][0][1]).hex(),
        bytes=1,sha256=sha(bytes(p['targets'][0][1]))) for p in packets]
    b.write('sites/labels.json',plain(dict(schema='natural-proposal-training-text-labels-v1',
        targets_only=True,generator_or_actor_input=False,labels=labels)))
    b.save('fixed_site_admission.json',dict(initial_text_all_empty=True,initial_text_all_zero_quality=True,
        feedback_matrix_shape=[32,44],feedback_columns=[21,37],exact_zero_feedback_words=512,
        target_free_site_collection_precedes_training_label_construction=True,
        actual_endpoint_state_policy_counts_and_nontext_bytes_equality_still_required=True))
    b.save('FIXTURE_SCOPE.json',dict(synthetic=True,original_media_and_CE_helper_kernel_mocked=True,
        complete_8x76payload_8x73leaf_and152_site_addressing_exercised=True,real_media_decode_claimed=False))
    def check():
        with replacements([(actual,'verify_batch',lambda *_args:copy.deepcopy(checked))]):
            baseline=actual.actual_batch(b,'actual/initial','a'*64,packets)
        sites=actual.verify_sites(b,baseline,dict(descriptor=dict(sha256='a'*64)),packets)
        if sites['audit']['sites']!=152 or baseline['failure']!=1:
            raise ValueError('Complete synthetic site and terminal completion arithmetic')
        return dict(sites=sites['audit'],actual=baseline['value'],codec_interval_kernel_mocked=True)
    r.check('actual_584_leaf_completion_152_site_mapping_with_mock_codec',check)

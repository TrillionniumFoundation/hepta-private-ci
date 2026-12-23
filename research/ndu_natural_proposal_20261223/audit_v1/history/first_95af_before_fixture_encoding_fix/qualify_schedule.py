"""Pure control fixtures for the new schedule; numeric and bank kernels are mock."""
from pathlib import Path

from audit_fixture_io import canonical, put
from control_fixture import replacements


def one_case(root, module, mode, warm_pass):
    root = Path(root)
    root.mkdir(mode=0o700,exist_ok=False)
    calls=[]
    def checkpoint(stem, mark):
        return dict(descriptor=dict(name='checkpoints/'+stem+'.f32le',bytes=3308588,sha256=mark*64),
                    checked=dict(synthetic_layout_mock=True))
    initial=checkpoint('initial','a')
    heads={8:checkpoint('supervised_08','8'),32:checkpoint('supervised_32','c')}
    joints={1:checkpoint('joint_01','1'),2:checkpoint('joint_02','2')}
    def value(prefix, state):
        return dict(value=dict(synthetic=True,prefix=prefix,checkpoint_sha256=state['descriptor']['sha256']),
                    batch_audit=dict(original_payload_names=[]))
    states={'actual/initial':initial,'actual/supervised_08':heads[8],
            'actual/supervised_32':heads[32],'actual/joint_01':joints[1],'actual/joint_02':joints[2]}
    values={name:value(name,state) for name,state in states.items()}
    warm=dict(selected_step=8 if warm_pass else None)
    joint=dict(selected_step=2)
    count=1 if mode=='qualify-only' else 5 if warm_pass else 3
    final=initial if count in (1,3) else joints[2]
    report=dict(initial_checkpoint=initial['descriptor'],initial_base_sha256=module.BASE_SHA,
        initialization_seconds=0.0,evaluation_payload_reads=0,encoder_forward_calls=0,
        frozen_encoder=True,original_actual_generator_unchanged=True,
        original_scientific_run_function_unchanged=False,general_recursive_NDU_completed=False,
        BP_free_claimed=False,train_initial_metrics=dict(synthetic=True),actual_batches=count,
        actual_trees=8*count)
    if mode=='qualify-only':
        report.update(loss_qualification=dict(synthetic=True),parameter_updates=0,checkpoint_count=1,
            actual_tree_count=8,actual_batch_count=1,final_checkpoint=initial['descriptor'],
            actual_training_trajectory_executed=False,updates_committed=0)
    else:
        report.update(supervised_selection=warm,supervised_steps=32,supervised_site_rows=4864,
            supervised_full_gradient_milestones=[8,32],supervised_moment_milestones=[8,32],
            all_internal_full_gradient_reconstruction_claimed=False,
            all_fixed_head_candidates_retained_and_scored=True,
            nonhead_parameter_words_equal_at_both_supervised_endpoints=True,
            evaluation_used_for_selection=False,actual_training_trajectory_executed=True,
            final_checkpoint=final['descriptor'],checkpoint_count=count,full_head_gradient_count=2,
            full_joint_gradient_count=2 if warm_pass else 0,full_head_moment_arrays=4,
            actual_tree_count=8*count,actual_head_emissions_and_decodes=608*count,
            actual_policy_calls=72*count,exact_leaf_scores=584*count,all_actual_payloads_saved=True,
            original_fee_excludes_additional_phase_compute=True,held_out_or_population_improvement_claimed=False,
            full_optimizer_numeric_replay_of_unsaved_internal_arrays_claimed=False,
            final_actual_evaluation=values['actual/joint_02' if warm_pass else 'actual/initial']['value'])
        if warm_pass:
            report.update(joint_selection=joint,joint_stage_skipped=False,joint_steps=2,
                all_fixed_joint_candidates_retained_and_scored=True,
                joint_second_step_uses_uncommitted_first_step=True,
                status='capability_restored_on_fixed_training_cohort',updates_committed=2)
        else:
            report.update(status='capability_not_restored',joint_stage_skipped=True,
                          joint_steps=0,updates_committed=0)
    config=dict(mode=mode,arm='phase_trainable',expected_initial_sha256=module.INITIAL_SHA,
                expected_base_sha256=module.BASE_SHA)
    class Bundle:
        def json(self,name,_cap):
            if name=='actual/initial/summary.json':
                return dict(synthetic=True)
            if name=='input_accesses.json':
                return dict(synthetic=True)
            raise ValueError('Unexpected mock semantic read '+name)
    class Bank:
        def load(self,split):
            calls.append('bank.load:'+split)
            if split!='train':
                raise ValueError('No evaluation payload permitted')
            return [dict(index=i) for i in range(8,16)]
        def verify_accesses(self,_value,mode):
            calls.append('access:'+mode)
            if mode!='pilot':
                raise ValueError('Inherited train-only access mode required')
            return dict(evaluation_accesses=0,training_accesses=72)
    def actual(_bundle,prefix,_sha,_packets):
        calls.append(prefix)
        return values[prefix]
    def head(*_args):
        calls.append('full32-head-trajectory')
        return heads,dict(synthetic=True)
    def joint_trajectory(*_args):
        calls.append('full2-joint-trajectory')
        return joints,dict(synthetic=True)
    def select(_bundle,_anchor,candidates,stage):
        calls.append('select:'+stage)
        if set(candidates)!=(set((8,32)) if stage=='supervised' else set((1,2))):
            raise ValueError('Both endpoints must exist before selection')
        return warm if stage=='supervised' else joint
    patches=[(module,'initial_checkpoint',lambda _b:initial),
        (module,'initialization',lambda *_a:dict(synthetic=True)),
        (module,'actual_batch',actual),(module,'verify_sites',lambda *_a:dict(audit=dict(synthetic=True))),
        (module,'head_trajectory',head),(module,'joint_trajectory',joint_trajectory),(module,'select',select)]
    put(root/'MOCK_INPUTS.json',canonical(dict(config=config,report=report,scope='All numerical/bank kernels mock')))
    with replacements(patches):
        result=module.run_schedule(Bundle(),config,report,Bank(),lambda *_a:dict(passed=True))
    expected=['bank.load:train','actual/initial']
    if mode!='qualify-only':
        expected+=['full32-head-trajectory','actual/supervised_08','actual/supervised_32','select:supervised']
        if warm_pass:
            expected+=['full2-joint-trajectory','actual/joint_01','actual/joint_02','select:joint']
    expected+=['access:pilot']
    if calls!=expected or set(result['report_fields_checked'])!=set(report):
        raise ValueError('Exact new complete schedule/order/report namespace differs')
    put(root/'MOCK_RESULT.json',canonical(dict(result=result,calls=calls,passed=True,
        actual_science_or_media_or_parameter_arrays_used=False)))
    return dict(mode=mode,warm_pass=warm_pass,actual_batches=count,calls=calls,
                complete_new_schedule_exercised_with_mock_numeric_kernels=True)


def qualify(root,module):
    Path(root).mkdir(mode=0o700,exist_ok=False)
    return [one_case(Path(root)/name,module,mode,warm) for name,mode,warm in
        (('qualification','qualify-only',False),('train_3','capability-train',False),
         ('train_5','capability-train',True))]

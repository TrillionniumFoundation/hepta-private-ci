"""Seal teacher, information boundary, all seven labels and the paired fit contract."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c


def main():
    parent = HERE.parent
    original = parent.parent/'root/transfer/qp_originals/materials/evaluator/value_core.py'
    qualification = c.load(HERE/'QUALIFICATION.json')
    anchor = c.load(HERE/'ANCHOR.json')
    assert qualification['completed'] and anchor['completed']
    names = ['CONTRACT.zh.md','prepare_anchor.py','prepare_teacher.py','risk_graph.py',
             'risk_summary.py','fit_core.py','policy.py','qualify.py','freeze_protocol.py']
    p = dict(schema='hepta-risk159-scientific-contract-v1',status_at_freeze='not_started',
        source_files={name:c.pin(c.read(HERE/name)) for name in names},
        shared_files={'io_tools.py':c.pin(c.read(parent/'io_tools.py'))},
        anchor=c.pin(c.read(HERE/'ANCHOR.json')),qualification=c.pin(c.read(HERE/'QUALIFICATION.json')),
        dataset_root=str(parent/'development_inputs_v1'),dataset=anchor['dataset'],
        parent=anchor['parent'],previous_evaluation_root=str(parent/'matched_development_evaluation_v1'),
        original_value_core=dict(file=str(original),**c.pin(c.read(original))),
        original_Actor_cache_qualification=c.pin(c.read(parent/'MINIMAL_AST_FEATURE_QUALIFICATION_V1.json')),
        preparation_output='/tmp/wsp-risk159-7b12-20261225-v1',
        data=dict(worlds=177,physical_states=76984,new_worlds=0,
            teacher_law='learned_only',evaluation_laws=['learned','independent'],
            independent_numeric_consumption='only_after_both_fit_parameter_artifacts_frozen',
            confirmation256_used_for_fitting=False,future_confirmation_exclusion_count=6480),
        risk=dict(gamma='1/4',alpha='19/20',lambda_hinge='5',eta=anchor['eta'],
            eta_rule='left VaR95 of fixed E6 learned equal-world pooled losses',
            cost_per_decision='1/100',edit_price_assumption='0',physical_price='UNKNOWN',
            fee_semantics='exact sum of original F64 edge-fee words',
            current_cost_convention='V includes current and future c; target=(E[V_next]-U0_base)/A',
            fee_range=['0','2'],eta_range=['-1','3'],EV_range=['-24','1'],
            all_formal_edges_including_zero_probability=True,maximum_decisions=7),
        fit=dict(dimensions=[3,53],feature_order=['H48','bias1','fee','remaining_tick/6','rho/A','A'],
            residual_forward='q0.copy for exact-zero delta, otherwise q0 + delta @ phi per state',
            radius='708199901541993/1125899906842624',ridge='1/65536',
            weights='1/(177 * number of legal augmented continuation rows in that world)',
            target='RN_F64(exact_normalized_teacher_Q - exact_value_of_parent_Q_word)',
            gram='sum w*X.T@X, symmetrize, add ridge I; same saved F64 matrices for both methods',
            direct='3 eigh + common nonnegative multiplier; max64 bracket doublings,96 bisections',
            direct_and_adam_projection_reserve='1-2^-40',
            adam=dict(steps=4096,learning_rate=.01,beta1=.9,beta2=.999,epsilon=1e-8,initialization='zero'),
            proof='exact Fraction LDL of saved G-ridge/2 I; exact rational Lagrangian residual bound',
            numerical_problem_scope='compiled binary64 Gram/RHS, not an exact real arithmetic teacher fit'),
        labels=['e6','analytic_belief_only','terminal_only_parent_belief','analytic_terminal_only',
                'exact_consistent_teacher','direct159','adam159'],
        common_fit_decoder='analytic learned posterior + common terminal rho/A',
        selection='no grid selection or replacement inside this stage; evaluate every fixed label',
        evaluation=dict(metrics=['mean','pooled_CVaR95','calls','fees','completion','J','F_eta','eta_gap','teacher_gap'],
            three_hard_budgets=['mean>=E6','pooled_CVaR95<=E6','calls<=E6'],
            inferential_claim='development descriptive and exact finite-model identities only'),
        limits=dict(preparation_CPU_soft=240,preparation_CPU_hard=260,preparation_wall=300,
            AS_bytes=2*1024**3,per_file_bytes=4*1024**2,total_output_bytes=64*1024**2,
            augmented_states_per_world=32768,augmented_states_total=524288,
            Fraction_bits_per_graph=16384,exact_Gram_LDL_pivot_bits=65536,
            cloud_CPU_profile='private-ml-cpu600-as16g-art96m-v1',
            cloud_numpy_reuse_only=['2.3.5','2.4.6'],install_dependencies=False),
        first_world_native_snapshot='development_000 complete augmented rows, no selection',
        failure_policy='retain every completed case/arm and current intent; no automatic retry or budget increase',
        actual_teacher_DPs_at_freeze=0,actual_weight_fits_at_freeze=0,production_adoption=False)
    identity = c.save(HERE,'PROTOCOL.json',p)
    print(c.encoded(identity).decode())


if __name__ == '__main__':
    main()

"""Freeze code and scientific decisions before any new entropy or outcomes."""
import datetime
import json
from pathlib import Path
from experiment_base import identity, save, INPUT_PINS, ARMS


def main():
    root = Path(__file__).resolve().parent
    paths = sorted(p for p in root.glob('*.py') if p.name!='freeze_protocol.py')
    protocol = {
        'schema':'hepta-belief-joint-interval-dev64-confirm128-v1',
        'frozen_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'source_files':{p.name:identity(p.read_bytes()) for p in paths},
        'input_pins':INPUT_PINS,'source_repo_commit':'f3f73e2a24371ddea2d72e50733649bb4c50d298',
        'source_closure_manifest':identity((root/'private_inputs/source_closure/SOURCE_IDENTITY.json').read_bytes()),
        'model':'E6 renewal 85-48-4; pocket4 financial performance is outside this experiment',
        'mutable_parameters':'49 Belief affine-head F64 words; 147 Continuation head words protected',
        'new_candidate_box':'each actual F64 parameter difference <=1/16, inward rounded identically for LP and Adam',
        'sampling':{'development_worlds':64,'confirmation_worlds':128,'iid_ood_weights':[.5,.5],
            'ood_definition':'original E6 training-domain shift; development already includes32 such OOD worlds, not zero-shot OOD for current editor',
            'development_reporting_groups':2,'confirmation_reporting_groups':4,'worlds_per_group_domain':16,
            'proposal_rng':'one independently saved 128-bit seed per proposal; NumPy PCG64; six original choices',
            'fixed_proposals_per_group_domain_cap':4096,'entropy_calls':2,
            'exclusions':'fixed known6032 for development; known6032 plus all development semantic signatures for confirmation',
            'within_phase_peer_duplicates':'retain; do not change exclusion set while sampling',
            'all_phase_publics_sealed_before_forward':True},
        'history_provenance':{'remote_source':'/home/qian-qi/wsp0b80-b49-fresh512-confirmation-v1/confirmation_once/generation/NEXT_KNOWN6032.private.jsonl',
            'source_jsonl_bytes':2434934,'source_jsonl_sha256':'5eb27423635bc16a0b836fbc59a6a697c1fd0b7956511d69dd8a70bcbc686c9a',
            'derivation':'original frozen Fresh512 generation unions prior5520 and all512, then sorts; mirror locally reconstructed exactly',
            'qualification':identity((root/'QUALIFICATION_SEEN.json').read_bytes()),
            'Fresh512_role':'seen discovery and regression diagnosis, never new confirmation'},
        'teacher':{'requested':'old49 actual Actor probability','source':'joint Brier/action/safe terminal sign guard',
            'fit_support':'parent-selected physical successor support, public transition rules only',
            'q_interval':'checkpoint bank[7] +/-1e-10, outward F64 rounding, clipped [0,1]',
            'statistical_confidence_interval':False,'formal_rounding_error_bound':False,
            'eval_truth_available_to_editor':False,'posterior_coverage':'measured under each evaluation law at all and parent-structural states'},
        'shared_head_fit':{'dimensions':49,'init':'parent, zero delta','methods':['HiGHS LP','Adam'],
            'objective':'mean_abs(Phi_delta-teacher_logit_shift)+100*mean_relu(A_delta-b)+1e-6*mean_abs(delta)',
            'teacher_logit_clip':[1e-12,1-1e-12],'adam_steps':8192,'adam_learning_rate':.01,
            'adam_momenta':[.9,.999],'adam_epsilon':1e-8,'gradient_model':'frozen-feature head only; no full-network BP claim',
            'hyperparameter_selection':'none, fixed single configuration','LP_wall_time_limit_seconds':60,
            'LP_tolerances':{'dual_feasibility':1e-9,'primal_feasibility':1e-9,'ipm_optimality':1e-10},
            'LP_numerical_feasibility_is_formal_proof':False,'actual_F64_producer_validation_required':True},
        'arms':list(ARMS),'laws':['learned stored tables','independent truth transition tables'],
        'information_order':['freeze protocol','save dev entropy and publics','fit on development',
            'save every candidate byte and producer validation','save confirm entropy and publics',
            'seal all confirmation actions','evaluate either law','report all arms without selection'],
        'primary_comparison':'lp49 versus adam49, same parameter set/box/teacher/objective; observed compute costs reported, not compute-matched',
        'quality':{'root_distribution':'exact rational per-world reward PMF, original physical DAG, no pruning',
            'pooled_CVaR':'exact directed Q128 bounds of uniform world mixture; never mean of world CVaRs',
            'metrics':['mean reward','loss CVaR95','worst payoff','worst world mean change','calls','fees','completion','root Brier'],
            'risk_coefficients':[0,.25,1,4],'Brier_added_to_return':False,'physical_compute_price':'Unpriced',
            'strata':['equal mixture all','iid','ood','four predeclared reporting groups'],
            'bootstrap':'optional diagnostic paired world-unit intervals; fixed E6/editors, not checkpoint/training-seed uncertainty',
            'multiple_comparisons':'diagnostic only, no candidate selection or automatic promotion'},
        'guard_theorem_conditions':['frozen representation, action mask, Q0..3 and physical dynamics',
            'all reached conditional terminal posteriors belong to supplied interval',
            'continuation/STOP preserved; Call/Put switch only if entire q interval favors new sign',
            'identical symmetric terminal payoffs and path fees'],
        'guard_claim':'under conditions, binary terminal payoff FOSD and equal stopping/calls/fees; law mismatch invalidates guarantee',
        'compute':{'preferred':'HeptaRuntime Colab private CPU600, account qiqian',
            'profile':'private-ml-cpu600-as16g-art96m-v1','gpu':False,
            'outputs':'28 <=2MiB tar-gzip shards plus summary and manifest; original source/truth are private inputs',
            'on_failure':'retain original candidate bytes/entropy/publics/logs; no outcome-driven redraw or hyperparameter change'},
        'production_changes':0,'automatic_promotion':False,
    }
    print(json.dumps(save(root/'FROZEN_PROTOCOL.json',protocol)))


if __name__=='__main__':
    main()

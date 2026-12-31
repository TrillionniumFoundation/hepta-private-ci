"""Complete missing numerical conditions without replaying any model or cold stage."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import importlib
import math
import os
from pathlib import Path
import resource
import sys
import time
from shared4 import *
from dyadic_readout import make_stored_readout


def run(freeze_path,freeze_sha,output):
    entered=time.monotonic();started_perf=time.perf_counter()
    if sys.flags.optimize:raise RuntimeError('Assertions must remain enabled')
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(1006632960,1006632960))
    for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
    f=check_freeze4(freeze_path,freeze_sha)
    old,v2,prior=verify_prior_boundary4()
    V=importlib.import_module(MODULE+'.verify')
    A,C,np,F=V.A,V.C,V.np,V.F
    output=Path(output);panel=V2/'actual_once/unique_panel';fields_path=panel/'inputs/ADMISSION.json'
    result=read_json(panel/'RESULTS.json');cold=read_json(panel/'COLD_RESULT.json')
    admission_identity=A.load_admission(fields_path)[2]
    assert result['admission_identity']==admission_identity
    assert result['source_identity']==A.verify_source_freeze(ORIGINAL_FREEZE,fields_path)
    assert result['source_sha256']==C.fingerprint()
    assert result['record_kind']=='LOGICAL_UNIQUE_PANEL_PROJECTION_NOT_PHYSICAL_EXECUTION_RECEIPT'
    assert digest(panel/'RESULTS.json')==prior['result_sha256']
    assert cold['prediction']==read_json(panel/'COLD_EXPECTED.json')
    schedules=C.load_schedule();fields=C.load_fields(fields_path)
    with gzip.open(panel/'EPISODES.jsonl.gz','rb') as stream:rows=[json.loads(line) for line in stream]
    assert len(rows)==1536
    counters=dict(reference_event_updates=0,reference_hypothesis_updates=0,reference_histories_completed=0,
        maximum_mass_sum_bit_length=0,deterministic_generator_replays=0)
    report=dict(schema='hepta.saved-data-numeric-audit.bd7197.v4',status='running',execution_id=EXECUTION_ID,
        utc=datetime.now(timezone.utc).isoformat(),adapter_freeze_sha256=freeze_sha,
        original_source_freeze_sha256=ORIGINAL_FREEZE,source_identity=result['source_identity'],
        science_execution_id=result['execution_id'],result_sha256=digest(panel/'RESULTS.json'),
        admission_identity=admission_identity,original_checker_status_retained='running_checkpoint_not_completion',
        original_bounded_contract_status='CLOSED_FAILED',separate_new_audit_budget_seconds=120.,
        original_checker_process_exit_retained=-15,v2_outer_real_exit_retained=1,
        inherited_completed_mechanical_prefix_rows=1280,inherited_completed_statistic_families=5,
        gap_q_rows_recomputed=0,mirrored_integer_references_derived=0,
        reference_counters=counters,mechanical_checks_pass=False,
        ideal_q_decision_ambiguous=dict(prior['ideal_q_decision_ambiguous']),
        exact_bank_vs_float_decision_changes=prior['exact_bank_vs_float_decision_changes'],
        new_independent_seeds=0,core_calls=0,model_calls=0,lp_calls=0,optimizer_calls=0,cold_replays=0,
        prefix_readout_evaluations=0,prefix_bootstrap_invocations=0,production_writes=0,
        logical_unique_panel_core_calls=252034,logical_unique_panel_reference_histories=1536,
        original_global_observed_maximum_readout_bound_restored=False,
        environment=environment(),prefix_checkpoint_sha256=digest(V3/'actual_once/NUMERIC_COMPLETION.json'),
        inherited_first1024_q_certificate_sha256=digest(V3/'actual_once/PREFIX_Q_CERTIFICATE.json'))
    output_file=output/'NUMERIC_COMPLETION.json'
    pair_directory=output/'verified_pairs';pair_directory.mkdir(exist_ok=False)
    def checkpoint_pair(g,pair,max_q,max_readout,current_report,current_counters):
        assert g==5 and 0<=pair<128
        durable_json(pair_directory/('PAIR_'+format(pair,'03d')+'.json'),dict(
            schema='hepta.saved-audit-verified-pair.v4',execution_id=EXECUTION_ID,adapter_freeze_sha256=freeze_sha,
            source_result_sha256=current_report['result_sha256'],scenario_index=g,pair=pair,
            complete_tail_rows=2*(pair+1),family_statistics_pending=True,
            maximum_q_error_exact_hex=dict(numerator=hex(max_q.numerator),denominator=hex(max_q.denominator)),
            maximum_tail_readout_bound_exact_hex=dict(numerator=hex(max_readout.numerator),denominator=hex(max_readout.denominator)),
            ideal_q_decision_ambiguous=dict(current_report['ideal_q_decision_ambiguous']),
            exact_bank_vs_float_decision_changes=current_report['exact_bank_vs_float_decision_changes'],
            actual_reference_counters=dict(current_counters)),exclusive=True)
        current_report['pair_checkpoints_completed']=pair+1
    durable_json(output_file,report)
    saved_q=read_json(V3/'actual_once/PREFIX_Q_CERTIFICATE.json')
    max_q=Fraction(int(saved_q['maximum_q_error_exact_hex']['numerator'],16),int(saved_q['maximum_q_error_exact_hex']['denominator'],16))
    prefix_scale_max=max(1.,saved_q['design_absolute_value_upper'])
    fast_readout=make_stored_readout(fields);readout_calls=[0]
    def counted_readout(field,h,observed):
        readout_calls[0]+=1
        return fast_readout(field,h,observed)
    complement=str.maketrans('+-','-+')
    try:
        for i in range(1024,1280,2):
            if time.monotonic()>=float(os.environ['HCSN_OUTER_DEADLINE_MONOTONIC']):raise TimeoutError('q certificate deadline')
            plus,minus=rows[i:i+2]
            assert (plus['mirror'],minus['mirror'])==(1,-1)
            assert (plus['scenario_index'],plus['pair'],plus['seed'])==(minus['scenario_index'],minus['pair'],minus['seed'])
            observations=plus['observations']
            assert set(observations)<={'+','-'} and observations.translate(complement)==minus['observations']
            reference=V.exact_joint(observations,counters)
            swapped=[reference[j^1] for j in range(24)]
            report['mirrored_integer_references_derived']+=1
            for row,ref in ((plus,reference),(minus,swapped)):
                assert len(row['joint'])==24
                errors=[abs(F(float(q))-r) for q,r in zip(row['joint'],ref)]
                max_q=max(max_q,*errors)
                report['gap_q_rows_recomputed']+=1
                values=list(row['joint'])
                for r in ('hcsn','ewma'):
                    values.extend(row['features'][r])
                    for a in row['ablations'][r].values():values.extend(a)
                assert all(math.isfinite(v) for v in values)
                prefix_scale_max=max(prefix_scale_max,*(abs(v) for v in values))
        assert counters['reference_histories_completed']==128 and counters['reference_event_updates']==8192
        assert counters['reference_hypothesis_updates']==98304 and report['gap_q_rows_recomputed']==256
        field_absolute_sums={name:sum((abs(F(float(v))) for v in field.flat),Fraction(0)) for name,field in fields.items()}
        prefix_bound=V.GAMMA*F(prefix_scale_max)*max(field_absolute_sums.values())+V.TINY
        prefix_certificate=dict(schema='hepta.saved-g4-q-gap-certificate.v4',rows=1280,newly_checked_rows=256,inherited_rows=1024,
            actual_exact_joint_calls=128,derived_mirror_references=128,reference_event_updates=8192,
            reference_hypothesis_updates=98304,all_observation_pairs_complementary=True,
            each_floating_q_checked_independently=True,q_tolerance_pass=max_q<=F(1e-12),
            maximum_q_error_upper=V.outward(max_q,1),
            maximum_q_error_exact_hex=dict(numerator=hex(max_q.numerator),denominator=hex(max_q.denominator)),
            design_absolute_value_upper=prefix_scale_max,
            conservative_readout_error_upper=V.outward(prefix_bound,1),
            conservative_bound_is_not_original_observed_maximum=True,
            original_prefix_readout_assertions_reused=20480,readout_recomputations=0,
            source_prior_checkpoint_sha256=report['prefix_checkpoint_sha256'])
        durable_json(output/'G4_Q_CERTIFICATE.json',prefix_certificate,exclusive=True)
        summaries={spec[0]:{r:result['summaries'][spec[0]]['comparisons'][C.PRIMARY[r]+'__vs__'+C.PARENTS[r]]['mean_accuracy_change']
            for r in C.PRIMARY} for spec in C.SCENARIOS[:5]}
        namespace=dict(vars(V))
        namespace.update(directory=panel,output_file=output_file,result=result,fields_path=fields_path,
            admission_identity=admission_identity,fields=fields,rows=rows,schedules=schedules,cold=cold,
            report=report,counters=counters,started=started_perf,summaries=summaries,
            maximum_q_error=max_q,maximum_readout_error=Fraction(0))
        here=Path(__file__).resolve().parent
        namespace['stored_readout']=counted_readout
        namespace['checkpoint_pair']=checkpoint_pair
        exec(compile((here/'original_tail_rules.py').read_text(),str(here/'original_tail_rules.py'),'exec'),namespace,namespace)
        max_q=namespace['maximum_q_error'];suffix_bound=namespace['maximum_readout_error']
        assert counters['reference_histories_completed']==384 and counters['reference_event_updates']==32768
        assert counters['reference_hypothesis_updates']==393216 and counters['deterministic_generator_replays']==256
        assert readout_calls[0]==4096
        namespace['compatible']=max_q<=F(1e-12)
        exec(compile((here/'original_final_rules.py').read_text(),str(here/'original_final_rules.py'),'exec'),namespace,namespace)
        assert report['status']=='completed' and report['mechanical_checks_pass']
        report.update(g4_q_gap_certificate_sha256=digest(output/'G4_Q_CERTIFICATE.json'),
            maximum_q_error_upper=V.outward(max_q,1),
            maximum_q_error_exact_hex=dict(numerator=hex(max_q.numerator),denominator=hex(max_q.denominator)),
            prefix_conservative_readout_error_upper=V.outward(prefix_bound,1),
            suffix_observed_maximum_readout_bound_upper=V.outward(suffix_bound,1),
            full_panel_conservative_readout_error_upper=V.outward(max(prefix_bound,suffix_bound),1),
            completed_tail_rows=256,tail_readout_enclosure_checks=4096,tail_bootstrap_invocations=1,
            actual_dyadic_readout_calls=readout_calls[0],dyadic_kernel_sha256=digest(here/'dyadic_readout.py'),
            composite_numeric_qualification_pass=bool(report['q_reference_tolerance_pass'] and
                all(v==0 for v in report['ideal_q_decision_ambiguous'].values())),
            unique_logical_reference_rows=1536,actual_new_reference_histories=384,
            original_three_failed_executions_preserved=True)
    except BaseException as error:
        report.update(status='failed',error=type(error).__name__+': '+str(error))
        raise
    finally:
        report['elapsed_since_leaf_entry_seconds']=time.monotonic()-entered
        report['maximum_rss_bytes']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        durable_json(output_file,report)
        print(json.dumps(dict(status=report['status'],actual_new_reference_histories=counters['reference_histories_completed'],
            composite_numeric_qualification_pass=report.get('composite_numeric_qualification_pass',False))),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for n in ('freeze','freeze-sha256','output'):ap.add_argument('--'+n,required=True)
    a=ap.parse_args();run(a.freeze,a.freeze_sha256,a.output)

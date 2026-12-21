"""Frozen synthetic arithmetic/schema/control qualification; zero real science inputs."""
import copy
import hashlib
import json
import math
import os
import resource
import struct
import subprocess
import sys
import time
from fractions import Fraction as F
from pathlib import Path


def valid(kind):
    c = dict(necessary_solve_analysis_started=1, necessary_solve_analysis_completed=1,
        shared_problem_load_started=1, shared_problem_load_completed=1, shared_integer_decoder_calls=1,
        shared_integer_decoder_rows=13165, shared_integer_coefficient_word_checks=1935255,
        shared_integer_H_word_checks=619850, original_rational_values_decoded=38483,
        saved_old_constant_predicates_checked=11094, saved_new_constant_predicates_checked=6022,
        saved_fixed_B_trust_predicates_checked=16404, original_R3_head_word_checks=196,
        selected_binding_started=1, selected_binding_completed=1, selected_groups=126,
        selected_original_states=179, selected_comparisons=479, selected_active_rows=377,
        selected_constant_predicates_checked=102, selected_strict_metadata=300,
        selected_H49_Fraction_values=6174, selected_terminal_Fraction_values=252,
        conic_compile_started=1, conic_compile_completed=1, fixed_B_radius_squared_terms=49,
        original_outward_rhs=13165, selected_outward_rhs=377, directed_F64_endpoints=13836,
        original_outer_box_endpoint_count=294, numerical_constraint_rows=13984,
        selected_A_coefficient_words=55419, solver_constructions_started=1,
        solver_constructions_completed=1, solver_calls_started=1, solver_calls_completed=1, solver_calls=1,
        terminal_vector_writes_started=3, terminal_vector_writes_completed=3, optimizer_internal_iterations=12)
    point = dict(checked=False, weak_pass=False, strict_pass=False)
    dual = dict(checked=False, excluded=False)
    if kind == 'weak_feasible':
        point = dict(checked=True, weak_pass=True, strict_pass=False, original46686_pass=True,
                     original147_box_pass=True, selected_weak_failed_count=0, selected_strict_failed_count=1)
        c.update(terminal_finite_point_checks_started=1, terminal_finite_point_checks_completed=1,
            final_exact_candidate_checks_started=1, final_exact_candidate_checks_completed=1,
            final_original_old_active_comparisons=8865, final_original_new_active_comparisons=4300,
            final_original_active_comparisons=13165, final_head_norm_summands=196, final_head_radius_checks=1,
            terminal_original_outer_box_checks=147, terminal_selected_pairwise_checks=479,
            final_Q_exact_dot_products=1, final_Q_exact_dot_terms=49,
            selected_point_forms_started=1, selected_point_forms_completed=1, selected_point_coefficient_products=49)
    if kind == 'excluded':
        dual = dict(checked=True, excluded=True, checks={
            'box_only': {'contradiction': True}, 'R4_only': {'contradiction': False},
            'fixed_dual_split': {'contradiction': False}})
        c.update(terminal_dual_checks_started=1, terminal_dual_checks_completed=1, dual_F64_Fraction_values=13836,
            dual_old_rows_started=13165, dual_old_rows_completed=13165, dual_old_RHS_products=13165,
            dual_old_dense_coefficient_numeric_checks=1935255, dual_new_rows_started=377,
            dual_new_rows_completed=377, dual_new_RHS_products=377, dual_support_batches_started=1,
            dual_support_batches_completed=1, dual_support_checks_completed=3,
            dual_support_center_products=147, dual_support_norm_products=294,
            dual_old_coefficient_products=49, dual_new_coefficient_products=49)
    status = {'weak_feasible': 'EXACT_REAL_NECESSARY_SUBSYSTEM_FEASIBLE',
              'excluded': 'EXACT_NECESSARY_DOMAIN_EXCLUDED',
              'unresolved': 'NUMERICAL_OR_EXACT_POSTCHECK_UNRESOLVED'}[kind]
    return dict(scientific_key='synthetic-control-fixture', scientific_completed=True, exit_code=0,
        status=status, counts=c, real_terminal_point=point, exact_dual=dual,
        new_real_parameter_points_checked=int(point['checked']), exact_original_necessary_real_domain_excluded=dual['excluded'],
        new_weight_candidates=0, new_F32_conversions=0, new_head_calls=0, new_argmax_calls=0,
        new_Actor_calls=0, new_value_DP_calls=0, new_advantage_rows=0, training_steps=0,
        all_inputs_and_sources_postverified=True, no_full_safe_action_or_quality_admission=True)


def main():
    root = Path(__file__).resolve().parent
    protocol_path = root/'PROTOCOL_FROZEN.json'
    protocol = json.loads(protocol_path.read_text())
    source = root.parent/'source'
    for name, pin in protocol['source_pins'].items():
        raw = (source/name).read_bytes()
        if len(raw) != pin['bytes'] or hashlib.sha256(raw).hexdigest() != pin['sha256']:
            raise ValueError('qualification source changed before invocation')
    out = root/'execution_v1'
    out.mkdir()
    sys.path.insert(0, str(source))
    import durable
    import outer_domain
    import compile_outer
    import result_contract
    durable.save(out/'CLAIM.json', dict(key=protocol['scientific_key'],
                 protocol_sha256=hashlib.sha256(protocol_path.read_bytes()).hexdigest(), actual_science_inputs=0))
    t, c = time.monotonic(), time.process_time()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    synthetic, arithmetic_count = [], {}
    for value in [F(0), F(1), F(-1), F(1, 3), F(-1, 3), F(1, 1 << 1075),
                  F(-1, 1 << 1075), F(1)+F(1, 1 << 54), F(16)-F(1, 1 << 60)]:
        lo = outer_domain.directed(value, False, arithmetic_count)
        hi = outer_domain.directed(value, True, arithmetic_count)
        assert F.from_float(lo) <= value <= F.from_float(hi)
        assert F.from_float(math.nextafter(lo, math.inf)) > value
        assert F.from_float(math.nextafter(hi, -math.inf)) < value
        synthetic.append(dict(kind='outward_pair', input=str(value), lower=lo.hex(), upper=hi.hex()))
    for value in [F(0), F(1), F(2), F(9, 16), F(16), F(16)-F(1, 1 << 40), F(1, 1 << 2148)]:
        upper = outer_domain.sqrt_up(value, arithmetic_count)
        assert F.from_float(upper)**2 >= value
        prior = math.nextafter(upper, -math.inf)
        assert prior < 0 or F.from_float(prior)**2 < value
        synthetic.append(dict(kind='sqrt_up', input=str(value), upper=upper.hex()))
    for value in [F(-1), F(1, 1 << 2000)]:
        try:
            outer_domain.sqrt_up(value, arithmetic_count)
        except ValueError:
            synthetic.append(dict(kind='sqrt_rejected', input=str(value)))
        else:
            raise AssertionError('invalid or correction-budget case must fail closed')
    h = [F(i-24, 16) for i in range(48)]+[F(1)]
    for target, competitor in [(1, 2), (0, 1), (3, 5), (4, 2)]:
        words = compile_outer.row_vector(dict(h=h, target=target, competitor=competitor)).tolist()
        expected = []
        for a in (1, 2, 3):
            sign = int(target == a)-int(competitor == a)
            expected.extend(sign*x for x in h)
        assert [F.from_float(x) for x in words] == expected
        synthetic.append(dict(kind='row_signs', target=target, competitor=competitor,
                              f64_word_sha256=hashlib.sha256(struct.pack('<147d', *words)).hexdigest()))
    fixture_protocol = dict(scientific_key='synthetic-control-fixture')
    positives = [valid(k) for k in ['unresolved', 'weak_feasible', 'excluded']]
    assert all(result_contract.inspect_result(x, fixture_protocol) == (True, []) for x in positives)
    invalid = []
    def reject(name, mutate):
        sample = valid('unresolved'); mutate(sample)
        try:
            complete, unmatched = result_contract.inspect_result(sample, fixture_protocol)
        except (ValueError, TypeError, KeyError):
            invalid.append(dict(case=name, rejected=True)); return
        assert not complete or unmatched
        invalid.append(dict(case=name, rejected=True, unmatched=unmatched))
    reject('completion_int', lambda x: x.update(scientific_completed=1))
    reject('exit_bool', lambda x: x.update(exit_code=False))
    reject('counts_bool', lambda x: x['counts'].update(solver_calls=True))
    reject('counts_negative', lambda x: x['counts'].update(extra=-1))
    reject('counts_missing', lambda x: x['counts'].pop('selected_groups'))
    reject('wrong_key', lambda x: x.update(scientific_key='foreign'))
    reject('dual_int_flag', lambda x: x['exact_dual'].update(checked=0))
    reject('proof_without_check', lambda x: x['exact_dual'].update(excluded=True))
    reject('point_without_check', lambda x: x['real_terminal_point'].update(weak_pass=True))
    reject('status_wrong', lambda x: x.update(status='Solved'))
    reject('unverified_inputs', lambda x: x.update(all_inputs_and_sources_postverified=False))
    reject('unmatched_work', lambda x: x['counts'].update(extra_stage_started=1))
    durable.save(out/'SYNTHETIC_ARITHMETIC.json', dict(cases=synthetic, actual_helper_counts=arithmetic_count))
    durable.save(out/'SCHEMA_CASES.json', dict(positive_fixtures=positives, rejected=invalid))
    receipts = []
    for case in ['unresolved', 'weak_feasible', 'bad_count']:
        case_root = out/case; (case_root/'source').mkdir(parents=True)
        for name in ['durable.py', 'run_scientific_once.py', 'result_contract.py']:
            (case_root/'source'/name).write_bytes((source/name).read_bytes())
        sample = valid('unresolved' if case == 'bad_count' else case)
        if case == 'bad_count':
            sample['counts']['solver_calls'] = True
        fake = "import json,sys\nfrom pathlib import Path\nimport durable\nresult=json.loads("+repr(json.dumps(sample))+ ")\n"\
               "p=json.loads(Path(sys.argv[1]).read_bytes())\nresult['scientific_key']=p['scientific_key']\n"\
               "durable.save(Path(sys.argv[2])/'RESULT_PUBLIC.json',result)\n"
        (case_root/'source/solve_necessary.py').write_text(fake)
        pins = {p.name: dict(bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                for p in (case_root/'source').glob('*.py')}
        p = dict(review_complete=True, automatic_retry=False, stage='singleton126_outer_necessary_solve',
                 maximum_solver_calls=1, maximum_candidates=0, maximum_real_parameter_points=1,
                 maximum_exact_dual_checks=1, scientific_key=protocol['scientific_key']+'-'+case,
                 source_pins=pins, shared_inputs={}, output=str(case_root/'worker_output'),
                 resource=dict(cpu_seconds=10, wall_seconds=15, memory_bytes=1 << 30, max_artifact_bytes=1 << 20))
        durable.save(case_root/'PROTOCOL.json', p)
        run = subprocess.run([sys.executable, str(case_root/'source/run_scientific_once.py'),
                              str(case_root/'PROTOCOL.json')], capture_output=True, timeout=25)
        (case_root/'STDOUT.log').write_bytes(run.stdout); (case_root/'STDERR.log').write_bytes(run.stderr)
        receipt = json.loads((case_root/'worker_output/PARENT_RECEIPT.json').read_text())
        expected = 'unknown_partial_bounded_by_durable_intents_and_protocol' if case == 'bad_count' else 'complete_result_and_durable_intents'
        assert run.returncode == 0 and receipt['work_accounting'] == expected and receipt['child_reaped'] is True
        receipts.append(dict(case=case, accounting=receipt['work_accounting'], parent_returncode=run.returncode,
                             child_CPU_observed=receipt['child_user_seconds_observed']+receipt['child_system_seconds_observed']))
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = dict(status='PASS_SYNTHETIC_OUTER_AND_CONTROL_QUALIFICATION',
        synthetic_outward_pairs=9, synthetic_sqrt_bounds=7, synthetic_sqrt_rejections=2,
        synthetic_row_sign_cases=4, positive_schema_cases=3, rejected_schema_cases=12,
        bounded_fake_children=3, fake_parent_receipts=receipts,
        actual_scientific_input_reads=0, actual_solver_constructions_or_calls=0,
        actual_model_head_Actor_DP_candidate_calls=0, parent_CPU_seconds=time.process_time()-c,
        direct_subprocess_tree_user_seconds_observed=usage.ru_utime-before.ru_utime,
        direct_subprocess_tree_system_seconds_observed=usage.ru_stime-before.ru_stime,
        wall_seconds=time.monotonic()-t, fixture_semantic_solver_counts_are_simulated_only=True)
    durable.save(out/'RESULT.json', result)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()

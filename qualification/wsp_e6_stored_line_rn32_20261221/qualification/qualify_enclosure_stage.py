"""Synthetic interval/storage composition and strict one-shot result accounting."""
import ast
import copy
import hashlib
import json
import shutil
import subprocess
import sys
import time
from fractions import Fraction as F
from pathlib import Path
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root/'source'))
import durable
import f32_box_projection as lattice
import projected_interval as geometry
import result_contract


def main():
    durable.checks_enabled()
    protocol = json.loads((root/'qualification/PROTOCOL_FROZEN.json').read_bytes())
    for name, pin in protocol['source_pins'].items():
        raw = durable.checked(dict(pin, path=str(root/'source'/name)))
        ast.parse(raw)
    durable.checked(dict(protocol['qualification_source'], path=str(Path(__file__))))
    output = root/'qualification/execution_v1'
    output.mkdir()
    cpu, wall = time.process_time(), time.monotonic()
    cases = [
        dict(name='constant_zero', q0=F(0), q1=F(0), lower=F(0), parent=F(0), eta=F(1, 8)),
        dict(name='positive_slope_nondyadic_t', q0=F(1), q1=F(3, 2), lower=F(1, 3), parent=F(5, 4), eta=F(1)),
        dict(name='negative_slope', q0=F(-1, 2), q1=F(-3, 4), lower=F(2, 7), parent=F(-5, 8), eta=F(1, 4)),
        dict(name='subnormal_and_signed_zero', q0=F(-1, 1 << 150), q1=F(3, 1 << 150), lower=F(0), parent=F(0), eta=F(1, 1 << 149)),
        dict(name='midpoint_even_lower', q0=F(1)+F(1, 1 << 24), q1=F(1)+F(1, 1 << 24), lower=F(0), parent=F(1), eta=F(1, 16), expected_word=0x3f800000),
        dict(name='midpoint_even_upper', q0=F(1)+F(3, 1 << 24), q1=F(1)+F(3, 1 << 24), lower=F(0), parent=F(1), eta=F(1, 16), expected_word=0x3f800002),
        dict(name='nonF32_parent_exact_radius_clips', q0=F(1, 2), q1=F(3, 2), lower=F(0), parent=F(1)+F(1, 1 << 30), eta=F(1, 7)),
        dict(name='large_finite_negative_slope', q0=F(1 << 100)+F(1 << 77), q1=F(1 << 100), lower=F(5, 11), parent=F(1 << 100), eta=F(1 << 78))]
    outcomes = []
    for case in cases:
        counts = geometry.empty_counts()
        t_bounds = (geometry.directed(case['lower'], False, counts), geometry.directed(F(1), True, counts))
        interval, trace = geometry.query_interval(case['q0'], case['q1'], t_bounds, counts)
        lw, uw = lattice.ceil_word(case['parent']-case['eta']), lattice.floor_word(case['parent']+case['eta'])
        lo, left_neighbors = geometry.validate_original_edge(lw, case['parent']-case['eta'], True, counts)
        hi, right_neighbors = geometry.validate_original_edge(uw, case['parent']+case['eta'], False, counts)
        stored_lo, low_record = geometry.stored_endpoint(interval[0], lw, uw, lo, hi, counts)
        stored_hi, high_record = geometry.stored_endpoint(interval[1], lw, uw, lo, hi, counts)
        samples = []
        for j in range(5):
            t = case['lower']+(1-case['lower'])*F(j, 4)
            exact = case['q0']+t*(case['q1']-case['q0'])
            t64 = float(t)
            d64 = float(case['q1'])-float(case['q0'])
            p64 = t64*d64
            x64 = float(case['q0'])+p64
            actual = F.from_float(x64)
            assert interval[0] <= exact <= interval[1] and interval[0] <= actual <= interval[1]
            saved = []
            for query in (exact, actual):
                rn = lattice.rn32_word(query)
                value = lattice.exact_value(rn)
                word = lw if value < lo else uw if value > hi else rn
                value = lattice.exact_value(word)
                assert stored_lo <= value <= stored_hi
                if 'expected_word' in case:
                    assert word == case['expected_word']
                saved.append(dict(query_exact=str(query), word=word, stored_exact=str(value)))
            samples.append(dict(t_exact=str(t), direct_and_declared_F64=saved))
        assert counts['directed_F64_completed'] == 8 and counts['interval_endpoint_products'] == 4
        assert counts['RN32_endpoint_completed'] == 2 and counts['original_box_endpoints_validated'] == 2
        outcomes.append(dict(case={k: str(v) if isinstance(v, F) else v for k, v in case.items()},
            query_trace=trace, lower_record=low_record, upper_record=high_record,
            original_lower_neighbors=left_neighbors, original_upper_neighbors=right_neighbors, samples=samples, counts=counts))
    durable.save(output/'SYNTHETIC_INTERVAL_CASES_AND_RESULTS.json', outcomes)
    support_counts = geometry.empty_counts()
    support, terms = geometry.linear_upper([1, -2, 0], [(F(0), F(1)), (F(-1), F(2)), (F(7), F(9))], support_counts)
    assert support == 3 and [(F(x)-support > 0) for x in (2, 3, 4)] == [False, False, True]
    invalid_neighbor = geometry.empty_counts()
    try:
        geometry.validate_original_edge(0x3f800001, F(1), True, invalid_neighbor)
        raise AssertionError('nonadjacent inward edge must be rejected')
    except ValueError:
        pass
    durable.save(output/'SYNTHETIC_SUPPORT_AND_REJECTION.json', dict(support_exact=str(support), terms=terms,
        strict_negative_zero_positive=[False, False, True], nonadjacent_edge_rejected=True, counts=support_counts))
    spec = dict(maximum_coordinate_analyses=147, fixed_group=196)
    counts = dict(enclosure_analysis_started=1, enclosure_analysis_completed=1,
        coordinate_analyses_started=147, coordinate_analyses_completed=147,
        directed_F64_started=884, directed_F64_completed=884, interval_endpoint_products=588,
        original_box_endpoints_validated=294, original_box_neighbor_probes=294,
        RN32_endpoint_started=294, RN32_endpoint_completed=294, stored_endpoint_clips=0,
        score_bound_products=49, linear_score_bounds_started=1, linear_score_bounds_completed=1,
        source_F64_Fraction_decodes=491)
    good = dict(scientific_completed=True, exit_code=0, counts=counts,
        strict_stored_image_exclusion=True, status='DECLARED_STORED_LINE_IMAGE_EXCLUDED')
    assert result_contract.inspect_result(good, spec) == (True, [])
    inconclusive = copy.deepcopy(good)
    inconclusive.update(strict_stored_image_exclusion=False, status='DECLARED_STORED_LINE_BOUND_INCONCLUSIVE')
    assert result_contract.inspect_result(inconclusive, spec) == (True, [])
    durable.save(output/'VALID_INCONCLUSIVE_RESULT.json', inconclusive)
    mutations = [('bool_count', 'counts.coordinate_analyses_completed', True),
        ('negative_count', 'counts.score_bound_products', -1), ('string_completion', 'scientific_completed', 'true'),
        ('bool_exit', 'exit_code', False), ('missing_directed', 'counts.directed_F64_completed', None),
        ('bool_exclusion', 'strict_stored_image_exclusion', 1), ('bad_status', 'status', 'PASS'),
        ('short_coverage', 'counts.coordinate_analyses_completed', 146),
        ('excess_neighbors', 'counts.original_box_neighbor_probes', 589),
        ('excess_clips', 'counts.stored_endpoint_clips', 295), ('unmatched_extra_intent', 'counts.extra_started', 1)]
    schema_outcomes = []
    for name, key, value in mutations:
        item = copy.deepcopy(good)
        parts = key.split('.')
        target = item if len(parts) == 1 else item[parts[0]]
        target[parts[-1]] = value
        try:
            complete, unmatched = result_contract.inspect_result(item, spec)
            assert not complete or unmatched
            outcome = 'unknown_by_unmatched_intent'
        except ValueError as exc:
            outcome = 'rejected: '+str(exc)
        schema_outcomes.append(dict(case=name, input=item, outcome=outcome))
    durable.save(output/'SCHEMA_CASES_AND_RESULTS.json', schema_outcomes)
    receipts = []
    for name, malformed in [('valid', False), ('bool_count', True)]:
        case = output/name
        source = case/'source'
        source.mkdir(parents=True)
        value = copy.deepcopy(good)
        if malformed:
            value['counts']['coordinate_analyses_completed'] = True
        for filename in ('run_scientific_once.py', 'durable.py', 'result_contract.py'):
            shutil.copyfile(root/'source'/filename, source/filename)
        fake = "import json,sys\nfrom pathlib import Path\nvalue="+repr(value)+"\n(Path(sys.argv[2])/'RESULT_PUBLIC.json').write_text(json.dumps(value)+'\\n')\n"
        (source/'enclose_stored_line.py').write_text(fake)
        child_protocol = dict(spec, review_complete=True, automatic_retry=False, stage='stored_line_interval_enclosure',
            scientific_key='synthetic-stored-line-'+name, maximum_solver_calls=0, maximum_candidates=0, shared_inputs={},
            output=str(case/'execution'), resource=dict(cpu_seconds=2, wall_seconds=5, memory_bytes=268435456, max_artifact_bytes=1048576),
            source_pins={p.name: durable.pin(p.read_bytes()) for p in source.glob('*.py')})
        pp = case/'PROTOCOL.json'
        durable.save(pp, child_protocol)
        child = subprocess.run([sys.executable, str(source/'run_scientific_once.py'), str(pp)], capture_output=True, timeout=15)
        durable.write_bytes(case/'STDOUT.log', child.stdout)
        durable.write_bytes(case/'STDERR.log', child.stderr)
        assert child.returncode == 0
        receipt = json.loads((case/'execution/PARENT_RECEIPT.json').read_bytes())
        assert receipt['child_reaped'] is True and receipt['exit_code'] == 0
        expected = 'unknown_partial_bounded_by_durable_intents_and_protocol' if malformed else 'complete_result_and_durable_intents'
        assert receipt['work_accounting'] == expected
        receipts.append(dict(case=name, accounting=expected))
    for name, pin in protocol['source_pins'].items():
        durable.checked(dict(pin, path=str(root/'source'/name)))
    result = dict(status='PASS_SYNTHETIC_STORED_LINE_QUALIFICATION', synthetic_interval_cases=len(cases),
        sample_parameter_values=40, direct_and_declared_F64_sample_images=80, strict_support_decisions=3,
        invalid_inward_edge_cases=1, malformed_schema_cases=len(schema_outcomes), positive_schema_cases=2,
        bounded_fake_children=2, receipts=receipts, actual_scientific_input_reads=0,
        actual_checkpoint_bound_or_candidate_computations=0, Actor_head_argmax_DP_solver_advantage_calls=0,
        qualification_parent_cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-wall)
    durable.save(output/'RESULT.json', result)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()

"""One exact interval proof for a declared stored-image family, not a candidate."""
import gzip
import hashlib
import json
import math
import struct
import sys
import time
import traceback
from fractions import Fraction as F
from pathlib import Path
import durable
import projected_interval as interval_math


def main(path, output):
    durable.checks_enabled()
    protocol = json.loads(path.read_bytes())
    assert protocol['review_complete'] and protocol['maximum_candidates'] == protocol['maximum_solver_calls'] == 0
    assert sys.version.split()[0] == protocol['python_version']
    started_cpu, started_wall = time.process_time(), time.monotonic()
    counts, files, coordinate_rows = interval_math.empty_counts(), [], []
    journal = output/'WORK_EVENTS.jsonl'
    result = dict(scientific_key=protocol['scientific_key'], scientific_completed=False,
        counts=counts, status='ADMISSION_STARTED', strict_stored_image_exclusion=False,
        native_head_calls=0, floating_head_matvecs=0, new_argmax_calls=0, Actor_calls=0,
        value_DP_calls=0, solver_calls=0, training_steps=0, new_weight_candidates=0,
        new_advantage_rows=0, Fresh6_read=False, blind_data_read=False,
        whole_Q147_domain_exclusion_claimed=False, actual_numpy_execution_domain_exclusion_claimed=False,
        source_parameters_outside_original_interval_excluded=False)
    def event(kind, **fields):
        durable.event(journal, kind, counts=counts.copy(), **fields)
    def save(name, value):
        raw = durable.json_bytes(value)
        if name.endswith('.gz'):
            raw = gzip.compress(raw, mtime=0)
        event('ARTIFACT_WRITE_INTENT', name=name, **durable.pin(raw))
        durable.write_bytes(output/name, raw)
        item = dict(name=name, **durable.pin(raw))
        files.append(item)
        event('ARTIFACT_WRITE_COMPLETED', **item)
    def identity(rec):
        return {k: rec[k] for k in ('bytes', 'sha256')}
    def budget(index):
        result['last_coordinate'] = index
        if time.process_time()-started_cpu > protocol['resource']['cpu_seconds']-5:
            raise TimeoutError('frozen CPU safety margin')
        if time.monotonic()-started_wall > protocol['resource']['wall_seconds']-5:
            raise TimeoutError('frozen parent-wait safety margin')
    def decode(raw):
        if len(raw) % 8:
            raise ValueError('whole F64 words required')
        values = []
        for (word,) in struct.iter_unpack('<d', raw):
            if not math.isfinite(word):
                raise ValueError('finite source F64 word required')
            values.append(F.from_float(word))
            counts['source_F64_Fraction_decodes'] += 1
        return values
    exit_code = 1
    try:
        counts['enclosure_analysis_started'] = 1
        event('STORED_LINE_ENCLOSURE_INTENT', group=protocol['fixed_group'], coordinates=147,
              directed_F64_endpoints=884, RN32_endpoints=294, score_products=49)
        data = {name: durable.checked(rec) for name, rec in protocol['shared_inputs'].items()}
        prior_protocols, prior_results = {}, {}
        for prefix in ('segment', 'witness', 'original_solver'):
            prior = json.loads(data[prefix+'_protocol'])
            prior_result = json.loads(data[prefix+'_result'])
            receipt = json.loads(data[prefix+'_parent'])
            assert prior_result['scientific_key'] == prior['scientific_key'] == receipt['key']
            assert prior_result['scientific_completed'] is True and prior_result['exit_code'] == 0
            assert receipt['protocol_sha256'] == hashlib.sha256(data[prefix+'_protocol']).hexdigest()
            assert receipt['work_accounting'] == 'complete_result_and_durable_intents'
            assert receipt['child_reaped'] is True and receipt['exit_code'] == 0
            prior_protocols[prefix], prior_results[prefix] = prior, prior_result
        old = prior_results['segment']
        assert old['status'] == 'ORIGINAL_ENDPOINT_AND_PROTECTION_INTERVAL_COMPLETE'
        assert old['all_segment_box_and_R4_by_convexity'] is True and old['original_B49_unchanged'] is True
        assert old['original_fixed_predicates']['all_saved_scalar_predicates_passed'] is True
        assert old['original_total_conditions_including_full196_R4'] == 46686
        assert prior_results['witness']['status'] == 'EXACT_REAL_PROTECTED_LINE_EXCLUDED'
        assert prior_results['witness']['first_witness_group'] == protocol['fixed_group'] == 196
        assert prior_results['original_solver']['new_weight_candidates'] == 0
        assert prior_results['original_solver']['solver']['status'] == 'PrimalInfeasible'
        for oldname, current in (('SHARED_PARAMETERS.f64le', 'shared_parameters'), ('e6_lift', 'e6_lift')):
            assert identity(prior_protocols['segment']['shared_inputs'][oldname]) == identity(protocol['shared_inputs'][current])
        for current in ('shared_parameters', 'e6_lift'):
            assert identity(prior_protocols['witness']['shared_inputs'][current]) == identity(protocol['shared_inputs'][current])
        for prior, listname, filename, current in (
                ('segment', 'artifacts', 'ORIGINAL_PROTECTION_LINE_INTERVAL.json', 'segment_interval'),
                ('witness', 'artifacts', 'group_00196_EXACT_WITNESS.private.json', 'witness_record'),
                ('original_solver', 'completed_artifacts', 'EXACT_STORAGE_DOMAIN.json', 'saved_storage_domain')):
            found = [rec for rec in prior_results[prior][listname] if rec['name'] == filename]
            assert len(found) == 1 and identity(found[0]) == identity(protocol['shared_inputs'][current])
        source_interval = json.loads(data['segment_interval'])
        witness = json.loads(data['witness_record'])
        assert source_interval == old['original_protection_line_interval'] == witness['interval']
        assert source_interval['nonempty'] is True and source_interval['lower_closed'] is True and source_interval['upper_closed'] is True
        lower, upper = F(source_interval['lower_exact']), F(source_interval['upper_exact'])
        assert F(0) <= lower <= upper == F(1)
        assert witness['group'] == 196 and witness['allowed_mask'] == 2 and witness['allowed_actions'] == [1]
        assert witness['e6_unsafe_action'] == 4 and witness['excludes_every_allowed_winner'] is True
        key = bytes.fromhex(witness['complete_group_key_hex'])
        assert len(key) == 406 and key[385] == key[388] == 1
        assert all(x in (0, 1) for x in key[384:390])
        raw_parameters = data['shared_parameters']
        assert len(raw_parameters) == 686*8 and len(data['e6_lift']) == 147*8
        q0 = decode(raw_parameters[:147*8])
        q1 = decode(data['e6_lift'])
        parent = decode(raw_parameters[490*8:637*8])
        coefficients = decode(key[:384]) + [F(1)]
        terminals = decode(key[390:406])
        assert str(terminals[0]) == witness['e6_scores_exact']['4'] == witness['q0_scores_exact']['4']
        assert str(terminals[1]) == witness['e6_scores_exact']['5'] == witness['q0_scores_exact']['5']
        domain = json.loads(data['saved_storage_domain'])
        assert domain['radius_center'] == 'original_full196_parent_Q147' and len(domain['bounds']) == 147
        eta = F(protocol['original_outer_box_halfside_exact'])
        assert eta == F(112263146002103006206191890674319089359, 340282366920938463463374607431768211456)
        t_bounds = (interval_math.directed(lower, False, counts), interval_math.directed(upper, True, counts))
        stored_intervals = []
        for index, (left, right, center, bound) in enumerate(zip(q0, q1, parent, domain['bounds'])):
            budget(index)
            counts['coordinate_analyses_started'] += 1
            event('COORDINATE_ENCLOSURE_INTENT', coordinate=index)
            assert bound['coordinate'] == index
            original_lo, original_hi = center-eta, center+eta
            assert F(bound['original_lower']) == original_lo and F(bound['original_upper']) == original_hi
            lw, uw = bound['lower_word'], bound['upper_word']
            lo, lo_neighbors = interval_math.validate_original_edge(lw, original_lo, True, counts)
            hi, hi_neighbors = interval_math.validate_original_edge(uw, original_hi, False, counts)
            assert lo <= hi and lo == F(bound['inner_lower']) and hi == F(bound['inner_upper'])
            query, trace = interval_math.query_interval(left, right, t_bounds, counts)
            slo, stored_lo = interval_math.stored_endpoint(query[0], lw, uw, lo, hi, counts)
            shi, stored_hi = interval_math.stored_endpoint(query[1], lw, uw, lo, hi, counts)
            assert original_lo <= slo <= shi <= original_hi
            stored_intervals.append((slo, shi))
            coordinate_rows.append(dict(coordinate=index, q0_exact=str(left), q1_exact=str(right), parent_exact=str(center),
                original_lower=str(original_lo), original_upper=str(original_hi), original_lower_word=lw, original_upper_word=uw,
                lower_neighbor_checks=lo_neighbors, upper_neighbor_checks=hi_neighbors,
                stored_lower=stored_lo, stored_upper=stored_hi, **trace))
            counts['coordinate_analyses_completed'] += 1
            event('COORDINATE_ENCLOSURE_COMPLETED', coordinate=index)
        save('ALL147_COORDINATE_ENCLOSURES.private.json.gz', coordinate_rows)
        counts['linear_score_bounds_started'] = 1
        event('SINGLE_SCORE_SUPPORT_INTENT', group=196, allowed_action=1, unsafe_action=4, products=49)
        score_upper, terms = interval_math.linear_upper(coefficients, stored_intervals[:49], counts)
        difference = terminals[0] - score_upper
        excluded = difference > 0
        save('GID196_STORED_IMAGE_SCORE_BOUND.private.json', dict(group=196, allowed_mask=2, allowed_action=1,
            unsafe_action=4, complete_group_key_hex=key.hex(), parameter_interval=source_interval,
            parameter_F64_interval=[str(x) for x in t_bounds], coefficient_terms=terms,
            fixed_terminal_exact=str(terminals[0]), WAIT_score_upper_exact=str(score_upper),
            terminal_minus_WAIT_lower_exact=str(difference), required_relation='strictly positive',
            strict_stored_image_exclusion=excluded, Cartesian_interval_extrema_are_not_a_candidate=True))
        event('SINGLE_SCORE_SUPPORT_COMPLETED', strict_stored_image_exclusion=excluded)
        for rec in protocol['shared_inputs'].values():
            durable.checked(rec)
        for name, pin in protocol['source_pins'].items():
            durable.checked(dict(pin, path=str(Path(__file__).resolve().parent/name)))
        counts['enclosure_analysis_completed'] = 1
        result.update(scientific_completed=True, strict_stored_image_exclusion=excluded,
            status='DECLARED_STORED_LINE_IMAGE_EXCLUDED' if excluded else 'DECLARED_STORED_LINE_BOUND_INCONCLUSIVE',
            terminal_minus_WAIT_lower_exact=str(difference), original_source_interval=source_interval,
            original46686_and147_box_full196_R4_kept_as_admission_predicates=True,
            fixed_B49_and_non_Q_identity_inherited_from_pinned_original_segment_execution=True,
            all_inputs_and_sources_postverified=True, actual_rounding_endpoint_conversions_are_new_math=True,
            complete_candidate_vector_or_model_created=False,
            rn32_binary_search_static_iteration_upper_bound=18816,
            internal_Fraction_and_search_operations_not_individually_metered=True,
            exclusion_scope='exact-real logits of specified RN32 plus original inward-box image of source t in original closed I; also includes declared staged RN64 query formation')
        event('STORED_LINE_ENCLOSURE_COMPLETED', strict_stored_image_exclusion=excluded)
        exit_code = 0
    except BaseException as exc:
        result.update(status='FAILED_PRESERVED', error=dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc()))
        event('STORED_LINE_ENCLOSURE_FAILURE', error=result['error'])
        if coordinate_rows and not any(x['name'] == 'ALL147_COORDINATE_ENCLOSURES.private.json.gz' for x in files):
            save('PARTIAL_COORDINATE_ENCLOSURES.private.json.gz', coordinate_rows)
    finally:
        result.update(exit_code=exit_code, cpu_seconds=time.process_time()-started_cpu,
                      wall_seconds=time.monotonic()-started_wall, artifacts=files)
        durable.save(output/'RESULT_PUBLIC.json', result)
        print(json.dumps(result, sort_keys=True), flush=True)
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2])))

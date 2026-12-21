"""One fixed multiplier subset, reusing independently checked old components."""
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
import dual_bound_math as proof
import durable
import singleton_rows
import target_rows


def main(path, output):
    durable.checks_enabled()
    protocol = json.loads(path.read_bytes())
    assert protocol['review_complete'] and protocol['maximum_candidates'] == protocol['maximum_solver_calls'] == 0
    assert sys.version.split()[0] == protocol['python_version']
    cpu, wall = time.process_time(), time.monotonic()
    counts, files, group_records = {}, [], []
    journal = output/'WORK_EVENTS.jsonl'
    result = dict(scientific_key=protocol['scientific_key'], scientific_completed=False, counts=counts,
        status='ADMISSION_STARTED', strict_support_contradiction=False, solver_calls=0, new_weight_candidates=0,
        new_real_parameter_points=0, native_head_calls=0, floating_head_calls=0, new_argmax_calls=0,
        Actor_calls=0, value_DP_calls=0, new_advantage_rows=0, training_steps=0, Fresh6_read=False,
        blind_data_read=False, general_NDU_objective_infeasibility_claimed=False,
        old_active_rows_reaggregated=0, old_constant_predicates_recomputed=0, new_parameter_R4_norm_evaluations=0)
    def add(name, n=1):
        counts[name] = counts.get(name, 0)+n
    def event(kind, **fields):
        durable.event(journal, kind, counts=counts.copy(), **fields)
    def save(name, value):
        raw = durable.json_bytes(value)
        if name.endswith('.gz'):
            raw = gzip.compress(raw, mtime=0)
        event('ARTIFACT_WRITE_INTENT', name=name, **durable.pin(raw))
        durable.write_bytes(output/name, raw)
        files.append(dict(name=name, **durable.pin(raw)))
        event('ARTIFACT_WRITE_COMPLETED', name=name)
    def identity(rec):
        return {k: rec[k] for k in ('bytes', 'sha256')}
    def budget(stage, index):
        result['last_stage'], result['last_index'] = stage, index
        if time.process_time()-cpu > protocol['resource']['cpu_seconds']-5:
            raise TimeoutError('frozen CPU safety margin')
        if time.monotonic()-wall > protocol['resource']['wall_seconds']-5:
            raise TimeoutError('frozen wait safety margin')
    def cached_fraction(text):
        value = F(text)
        add('cached_old_Fraction_values')
        return value
    exit_code = 1
    try:
        add('necessary_analysis_started')
        event('NECESSARY126_ANALYSIS_INTENT', maximum_selected_groups=126, maximum_pairwise_rows=630)
        data = {name: durable.checked(rec) for name, rec in protocol['shared_inputs'].items()}
        priors, prior_results = {}, {}
        for prefix in ('original_solver', 'previous_dual', 'full_safe'):
            prior = json.loads(data[prefix+'_protocol'])
            value = json.loads(data[prefix+'_result'])
            parent_receipt = json.loads(data[prefix+'_parent'])
            assert value['scientific_completed'] is True and value['exit_code'] == 0
            assert value['scientific_key'] == prior['scientific_key'] == parent_receipt['key']
            assert parent_receipt['protocol_sha256'] == hashlib.sha256(data[prefix+'_protocol']).hexdigest()
            assert parent_receipt['work_accounting'] == 'complete_result_and_durable_intents'
            assert parent_receipt['child_reaped'] is True and parent_receipt['exit_code'] == 0
            priors[prefix], prior_results[prefix] = prior, value
        old = prior_results['previous_dual']
        assert old['status'] == 'EXACT_ORIGINAL_REAL_CONTRACT_EXCLUDED'
        assert old['original_46686_contract_and_parent_box_R4_preserved'] is True
        assert old['original_positive_margins_unchanged'] is True
        assert old['counts']['old_comparison_rows_completed'] == 13165
        for field, expected in (('saved_old_constant_predicates_checked', 11094),
                                ('saved_new_constant_predicates_checked', 6022),
                                ('saved_fixed_B_trust_predicates_checked', 16404)):
            assert old['counts'][field] == expected
        independent = json.loads(data['previous_dual_review'])
        assert independent['status'] == 'PASS_INDEPENDENT_EXACT_CERTIFICATE'
        assert independent['all_147_old_new_combined_coefficients_and_scalar_RHS_match'] is True
        assert independent['witness_sha256'] == protocol['shared_inputs']['previous_weighted_components']['sha256']
        assert independent['result_sha256'] == protocol['shared_inputs']['previous_dual_result']['sha256']
        assert independent['protocol_sha256'] == protocol['shared_inputs']['previous_dual_protocol']['sha256']
        for prior, filename, current in (
                ('previous_dual', 'EXACT_WEIGHTED_ROW_AND_SUPPORT.private.json', 'previous_weighted_components'),
                ('original_solver', 'SOLVER_TERMINAL_z.f64le', 'saved_dual'),
                ('original_solver', 'TARGET_ACTIVE_IDENTITY.u32le', 'saved_target_mapping'),
                ('original_solver', 'EXACT_STORAGE_DOMAIN.json', 'saved_storage_domain')):
            matches = [x for x in prior_results[prior]['completed_artifacts'] if x['name'] == filename]
            assert len(matches) == 1 and identity(matches[0]) == identity(protocol['shared_inputs'][current])
        for old_key, current in (('group_records', 'groups'), ('saved_dual', 'saved_dual'),
                                 ('saved_target_mapping', 'saved_target_mapping'), ('SHARED_PARAMETERS.f64le', 'shared_parameters')):
            assert identity(priors['previous_dual']['shared_inputs'][old_key]) == identity(protocol['shared_inputs'][current])
        assert identity(priors['full_safe']['shared_inputs']['groups']) == identity(protocol['shared_inputs']['groups'])
        safe = prior_results['full_safe']
        assert safe['status'] == 'COMPLETE_FULL_SIX_ACTION_SAFE_SET_EXTENSION'
        matches = [x for x in safe['artifacts'] if x['name'] == 'FULL_GROUP_ALLOWED_MASK.u8']
        assert len(matches) == 1 and identity(matches[0]) == identity(protocol['shared_inputs']['full_safe_masks'])
        cached = json.loads(data['previous_weighted_components'])
        c_old, parent, u = ([cached_fraction(x) for x in cached[name]] for name in ('c_old', 'parent', 'u'))
        d_old, eta, radius2, fixed_b2 = (cached_fraction(cached[name]) for name in
                                       ('d_old', 'eta', 'radius_squared', 'fixed_B_parent_distance_squared'))
        assert len(c_old) == len(parent) == len(u) == 147
        assert eta == F(protocol['original_outer_box_halfside_exact']) and radius2+fixed_b2 == 16
        domain = json.loads(data['saved_storage_domain'])
        assert str(radius2) == domain['original_available_Q_radius_squared']
        assert str(fixed_b2) == domain['fixed_B_parent_distance_squared']
        parameter = data['shared_parameters']
        assert len(parameter) == 686*8
        for j, (value,) in enumerate(struct.iter_unpack('<d', parameter[490*8:637*8])):
            assert math.isfinite(value) and F.from_float(value) == parent[j]
            add('original_parent_F64_Fraction_checks')
        # Original old rows and their positive margins remain authoritative.
        # Only their independently checked weighted components are reused here.
        add('complete_group_load_started')
        event('COMPLETE_GROUP_JOIN_INTENT')
        records = target_rows.load_group_records(Path(protocol['shared_inputs']['groups']['path']), protocol['shared_inputs']['groups'])
        add('complete_group_load_completed')
        counts.update(metadata_rows_joined=len(records['rows']), complete_input_groups=len(records['groups']))
        selected = singleton_rows.selected_groups(records, data['full_safe_masks'], protocol['selected_group_count'])
        counts['full_safe_masks_validated'] = len(records['groups'])
        specs, mapping_counts = singleton_rows.bind_original_mapping(records, selected, data['saved_target_mapping'], 63733, 72756)
        counts.update(mapping_counts, selected_groups=len(selected))
        assert len(selected) == 126 and counts['selected_comparisons'] <= 630
        save('FIXED_SINGLETON_SELECTION.private.json', dict(selection_rule=protocol['selection_rule'],
            groups=[dict(group=g, target=records['groups'][g]['target'], old_action=records['groups'][g]['old'],
                         e6_action=records['groups'][g]['e6'], allowed_mask=data['full_safe_masks'][g],
                         rows=records['groups'][g]['rows'], key_sha256=hashlib.sha256(records['groups'][g]['key']).hexdigest()) for g in selected],
            all_original_active_row_ids_bound=True, mapping_counts=mapping_counts))
        # The next block is the only new weighted-row aggregation.
        z = data['saved_dual']
        assert len(z) == 77340*8
        c_new, d_new = [F(0)]*147, F(0)
        for name in ('selected_group_checks_started', 'selected_group_checks_completed',
                     'selected_active_rows_started', 'selected_active_rows_completed', 'selected_constant_rows_checked',
                     'selected_strict_rows', 'saved_dual_words_decoded', 'new_rhs_products', 'new_coefficient_products',
                     'selected_H49_Fraction_values', 'selected_terminal_Fraction_values'):
            counts[name] = 0
        for position, gid in enumerate(selected):
            budget('selected_weighted_group', position)
            add('selected_group_checks_started')
            event('SELECTED_GROUP_AGGREGATION_INTENT', group=gid, comparisons=len(specs[gid]))
            group = records['groups'][gid]
            h, fixed = target_rows.hidden_fractions(group['key']), target_rows.fixed_scores(group['key'])
            add('selected_H49_Fraction_values', 49)
            add('selected_terminal_Fraction_values', 2)
            weights, row_records = [F(0)]*3, []
            for spec in specs[gid]:
                target, competitor = spec['target'], spec['competitor']
                add('selected_strict_rows', int(spec['strict']))
                if spec['active_index'] is None:
                    margin = fixed[target]-fixed[competitor]
                    good = margin > 0 if spec['strict'] else margin >= 0
                    assert good, 'same original target constants must retain their original tie semantics'
                    add('selected_constant_rows_checked')
                    row_records.append(dict(spec, constant_margin_exact=str(margin), original_constant_pass=True))
                    continue
                add('selected_active_rows_started')
                index = spec['active_index']
                raw_word = z[8*(13165+index):8*(13165+index+1)]
                word = struct.unpack('<d', raw_word)[0]
                assert math.isfinite(word)
                weight = max(F(0), F.from_float(word))
                add('saved_dual_words_decoded')
                rhs = fixed.get(competitor, F(0))-fixed.get(target, F(0))
                d_new += weight*rhs
                add('new_rhs_products')
                for action, sign in ((target, 1), (competitor, -1)):
                    if action in (1, 2, 3):
                        weights[action-1] += sign*weight
                add('selected_active_rows_completed')
                row_records.append(dict(spec, saved_dual_word_hex=raw_word.hex(),
                    nonnegative_multiplier_exact=str(weight), original_unstrengthened_rhs_exact=str(rhs),
                    strict_relaxed_to_nonstrict=True))
            add('new_coefficient_products', proof.add_form(c_new, h, weights))
            group_records.append(dict(group=gid, complete_group_key_hex=group['key'].hex(),
                rows=group['rows'], target=group['target'], original_R3_action=group['old'], e6_action=group['e6'],
                full_safe_mask=data['full_safe_masks'][gid], per_block_weights=[str(x) for x in weights], comparisons=row_records))
            add('selected_group_checks_completed')
            event('SELECTED_GROUP_AGGREGATION_COMPLETED', group=gid)
        assert counts['selected_active_rows_completed']+counts['selected_constant_rows_checked'] == counts['selected_comparisons']
        assert counts['new_coefficient_products'] <= protocol['maximum_new_coefficient_products'] == 61740
        save('SELECTED_WEIGHTED_GROUPS.private.json.gz', group_records)
        c, d = [x+y for x, y in zip(c_old, c_new)], d_old+d_new
        lower_dual = [max(F(0), -x) for x in u]
        upper_dual = [max(F(0), x) for x in u]
        add('support_check_batches_started')
        event('THREE_ORIGINAL_DOMAIN_SUPPORT_CHECKS_INTENT')
        checks, details = proof.support_checks(c, d, parent, eta, radius2, lower_dual, upper_dual)
        assert details['u'] == [str(x) for x in u]
        add('support_check_batches_completed')
        counts.update(support_checks_completed=3, support_center_products=147, support_norm_products=294)
        excluded = any(value['contradiction'] for value in checks.values())
        details.update(c_old=cached['c_old'], d_old=cached['d_old'], c_new=[str(x) for x in c_new], d_new=str(d_new),
            fixed_B_parent_distance_squared=str(fixed_b2), selected_group_ids=selected,
            old_weighted_components_pin=protocol['shared_inputs']['previous_weighted_components'],
            original_active_rows_reaggregated=0, old_positive_margins_unchanged=True,
            nonselected_new_action_rows_have_zero_weight=True)
        save('EXACT_NECESSARY126_SUPPORT.private.json', details)
        event('THREE_ORIGINAL_DOMAIN_SUPPORT_CHECKS_COMPLETED', contradiction=excluded)
        for rec in protocol['shared_inputs'].values():
            durable.checked(rec)
        for name, pin in protocol['source_pins'].items():
            durable.checked(dict(pin, path=str(Path(__file__).resolve().parent/name)))
        add('necessary_analysis_completed')
        result.update(scientific_completed=True, strict_support_contradiction=excluded,
            status='EXACT_SINGLETON126_NECESSARY_DOMAIN_EXCLUDED' if excluded else 'FIXED_SAVED_MULTIPLIER_NOT_PROVEN',
            support_checks=checks, cached_old_vector_reused_without_reaggregation=True,
            all_original13165_active_and46686_numeric_contract_and147_box_full196_R4_kept=True,
            other_new_action_targets_unconstrained_in_this_necessary_subset=True,
            positive_support_proof_domain='frozen all-state two-law nonnegative-R3-advantage sufficient repair family with original exact-real action and protection predicates',
            failed_support_checks_do_not_imply_feasibility=True, internal_Fraction_operations_not_individually_metered=True,
            selected_original_rows_covered=sum(len(records['groups'][gid]['rows']) for gid in selected),
            all_inputs_and_sources_postverified=True)
        event('NECESSARY126_ANALYSIS_COMPLETED', contradiction=excluded)
        exit_code = 0
    except BaseException as exc:
        result.update(status='FAILED_PRESERVED', error=dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc()))
        event('NECESSARY126_ANALYSIS_FAILURE', error=result['error'])
        if group_records and not any(x['name'] == 'SELECTED_WEIGHTED_GROUPS.private.json.gz' for x in files):
            save('PARTIAL_SELECTED_GROUPS.private.json.gz', group_records)
    finally:
        result.update(exit_code=exit_code, cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-wall, artifacts=files)
        durable.save(output/'RESULT_PUBLIC.json', result)
        print(json.dumps(result, sort_keys=True), flush=True)
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2])))

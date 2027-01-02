"""Read original event-hold records only; no scientific source imports or calls.

This saved-record verifier was written after the local temporary filesystem reset.
The earlier AST-only verifier was lost before execution. Science is not repeated.
Floor intervals and gradient coefficients remain the stated numerical trust boundary.
"""
import argparse
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import io
import json
import math
from pathlib import Path
import traceback
import zipfile

ARTIFACT_SHA = 'a3288b345bbf84747beaf7c0d4b90b8c90009bd7f8c5ff147af7be95f266e77e'
FREEZE_SHA = '2b073296424ce026f588064f9aee2a49d7d3a4fb0557aa3ffd9072300904d4d7'
WRAPPER_SHA = '02d2767de0f71891cc83c6427cc12b3f728fc152fa48e9f33143166a9da5422a'
INPUT_SHA = '083def3e2a213531440bd60899b8c4909fd3e1dcdcd0650fb138e48128070dca'
checks = []

def ck(value, label):
    checks.append({'id': label, 'passed': bool(value)})
    if not value:
        raise AssertionError(label)

def sha(value):
    return hashlib.sha256(value).hexdigest()

def js(value):
    def bad(s):
        raise ValueError('nonfinite JSON constant: ' + s)
    return json.loads(value, parse_constant=bad)

def readzip(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        ck(len(names) == len(set(names)), 'zip_unique_names')
        ck(all(n == Path(n).name and n not in ('', '.', '..') for n in names), 'zip_flat_regular_names')
        ck(z.testzip() is None, 'zip_crc_all')
        return {n: z.read(n) for n in names}

def group_id(r):
    parts = r['id'].split(':')
    return ':'.join(parts[:2]) if parts[0] in ('fixed', 'event') else parts[0]

def profile_for(group, profiles):
    return profiles[group.split(':')[1]] if ':' in group else profiles['single_two']

def max_segments(group):
    if group.startswith('fixed:'): return 3
    if group.startswith('event:'): return 5
    return {'guards': 5, 'finite': 2, 'alias': 3}[group]

def expected_contract(profile, segments, interval):
    names = ('beta', 'diffusion', 'reset', 'refractory', 'kind', 'coordinate')
    cells = [{k: (v if k == 'kind' else str(F(v))) for k, v in zip(names, row)} for row in profile['cells']]
    start = F(profile['grid'][0]); duration = F(profile['duration'])
    return dict(cells=cells, duration_exact=str(duration), root_start_exact=str(start),
                deadline_exact=str(start + duration), caps_exact=[str(F(v)) for v in profile['caps']],
                resource_weights=profile['weights'], resource_initial=profile['initial'],
                resource_budget=profile['budget'], epsilon_exact=str(F(profile['epsilon'])),
                root_delta_exact=str(F(profile['delta'])), precision=100,
                max_segments=segments, minimum_risk_interval=interval)

def inspect_snapshot(state, profile, segments, interval, label):
    contract = expected_contract(profile, segments, interval)
    ck(state['root_contract'] == contract, label + ':complete_frozen_physics')
    lower, upper = map(F, interval)
    initial = F(profile['epsilon']) - upper
    balance = F(state['balance_exact']); spent = F(state['prepaid_spent_exact'])
    ck(0 <= lower <= upper <= 1, label + ':minimum_risk_interval')
    ck(F(state['initial_balance_exact']) == initial and 0 <= balance <= initial,
       label + ':initial_balance_no_replenishment')
    ck(spent == initial - balance and upper + spent <= F(profile['epsilon']), label + ':root_bound_and_exact_spend')
    cursor = F(state['cursor_exact'])
    ck(F(contract['root_start_exact']) <= cursor <= F(contract['deadline_exact']), label + ':cursor_in_root')
    issued, closed = state['issued_segments'], state['closed_segments']
    ck(type(issued) is int and type(closed) is int and 0 <= closed <= issued <= segments,
       label + ':finite_counters')
    ck(issued - closed == int(state['pending'] is not None), label + ':single_pending')
    ck(state['completed'] is (cursor == F(contract['deadline_exact'])), label + ':completed_exact')
    ck(state['physical_execution_observed'] is False and state['owner_writes'] == 0,
       label + ':external_execution_scope')

def protocol_request(group, index, before, profile, protocol):
    start = F(profile['grid'][0]); duration = F(profile['duration']); end = start + duration
    balance = F(before['balance_exact'])
    if group.startswith('fixed:'):
        grid = list(map(F, profile['grid']))
        now, latest, stop = grid[index], grid[index + 1], grid[index + 1]
        nominal = list(map(F, profile['nominals'][index])); allowance = balance / (4 - index)
    elif group.startswith('event:'):
        spec = protocol['event_schedule']['fraction_of_root_duration'][index]
        now, latest, stop = (start + F(spec[k]) * duration for k in ('start', 'latest', 'stop'))
        nominal = list(map(F, profile['nominals'][spec['nominal_index']]))
        allowance = balance / (6 - index)
    elif group == 'guards':
        now, latest, stop = ((start, start + duration / 2, start + duration / 4) if index == 0
                             else (start + duration * F(3, 8), end, end))
        nominal = list(map(F, profile['nominals'][index])); allowance = balance / 4
    elif group == 'finite':
        now, latest, stop = start, end, start
        nominal = [F(-1)] * len(profile['caps']); allowance = balance / 4
    elif group == 'alias':
        now, latest, stop = ((start, start + duration / 2, start) if index == 0
                             else (start + duration / 3, end, end))
        nominal = list(map(F, profile['nominals'][0 if index == 0 else 2]))
        allowance = balance / (4 if index == 0 else 5)
    else:
        raise AssertionError('unknown group')
    return dict(start_exact=str(now), latest_exact=str(latest), nominal_exact=list(map(str, nominal)),
                allowance_exact=str(allowance)), stop

def audit_records(files, source):
    protocol = js(source['EVENT_HOLD_PROTOCOL.json']); old = js(source['HOLD_PROTOCOL.json'])
    ck(protocol['profiles'] == old['profiles'], 'seven_original_profiles_exact')
    profiles = {p['name']: p for p in protocol['profiles']}
    records, rejects, index = [js(files[n]) for n in ('RECORDS.json', 'REJECTIONS.json', 'PROFILES_INDEX.json')]
    ck(len(records) == 108 and len(rejects) == 78 and len(index) == 17, 'all_record_counts')
    ck(len({r['id'] for r in records}) == 108, 'record_identity_unique')
    last, intervals, counts, seen_snapshots, expected_stops = {}, {}, {}, {}, {}
    zero_closes = 0; positive_zero_closes = 0; legacy = 0
    for row in records:
        label = row['id']; group = group_id(row); p = profile_for(group, profiles)
        segments = max_segments(group); before, after, ret = row['before'], row['after'], row['returned']
        interval = before['root_contract']['minimum_risk_interval']
        if p['name'] in intervals:
            ck(interval == intervals[p['name']], label + ':same_profile_floor_interval')
        else:
            intervals[p['name']] = interval
        inspect_snapshot(before, p, segments, interval, label + ':before')
        inspect_snapshot(after, p, segments, interval, label + ':after')
        if group in last:
            ck(before == last[group], label + ':continuous_complete_state')
        else:
            ck(before['issued_segments'] == before['closed_segments'] == 0 and before['pending'] is None
               and before['cursor_exact'] == str(F(p['grid'][0]))
               and before['balance_exact'] == before['initial_balance_exact'], label + ':initial_complete_state')
        counts.setdefault(group, {'prepare': 0, 'close': 0})
        predicted = deepcopy(before)
        if row['operation'] == 'prepare':
            wanted, stop = protocol_request(group, counts[group]['prepare'], before, p, protocol)
            ck(row['input'] == wanted, label + ':original_frozen_schedule_and_allowance')
            expected_stops[group] = stop
            now, end, allowance = F(wanted['start_exact']), F(wanted['latest_exact']), F(wanted['allowance_exact'])
            caps, nominal, coeff = list(map(F, p['caps'])), list(map(F, wanted['nominal_exact'])), list(map(F, ret['coefficient_upper_exact']))
            ck(before['pending'] is None and F(before['cursor_exact']) <= now < end <= F(before['root_contract']['deadline_exact'])
               and before['issued_segments'] < segments and 0 <= allowance <= F(before['balance_exact']), label + ':admissible_prepare')
            ck(len(caps) == len(nominal) == len(coeff) and all(c >= 0 for c in coeff), label + ':nonnegative_gradient_shape')
            ck(type(ret['segment']) is int and ret['segment'] == before['issued_segments']
               and ret['start_exact'] == wanted['start_exact'] and ret['latest_stop_exact'] == wanted['latest_exact']
               and ret['nominal_exact'] == wanted['nominal_exact'] and ret['allowance_exact'] == wanted['allowance_exact'],
               label + ':complete_request_identity')
            projection = ret['projection']; raw = list(map(F, projection['action'])); eta = F(projection['multiplier'])
            metric = [1 / (2 * F(c[1])) for c in p['cells']]
            dot = -sum((a*c for a,c in zip(raw, coeff)), F(0)); minimum = -sum((a*c for a,c in zip(caps, coeff)), F(0))
            bound = allowance + minimum
            objective = sum((h*(a-m)**2/2 for h,a,m in zip(metric,raw,nominal)),F(0))
            ck(len(raw) == len(caps) and eta >= 0 and dot <= bound and eta*(dot-bound) == 0, label + ':exact_dual_feasibility')
            ck(raw == [max(-u,min(u,m+eta*c/h)) for u,m,c,h in zip(caps,nominal,coeff,metric)], label + ':exact_KKT_stationarity')
            ck(projection['status'] == 'optimal' and projection['exact_kkt_verified'] is True
               and [F(projection[k]) for k in ('risk_dot','bound','minimum_dot','objective')] == [dot,bound,minimum,objective],
               label + ':projection_record_arithmetic')
            stored = []
            ck(len(ret['action']) == len(caps), label + ':stored_shape')
            for j, (value, a, cap) in enumerate(zip(ret['action'],raw,caps)):
                ck(type(value) is float and math.isfinite(value), label + ':finite_float:' + str(j))
                x = F.from_float(value); prior = math.nextafter(value, -math.inf)
                ck(-cap <= a <= x <= cap and (not math.isfinite(prior) or F.from_float(prior) < a),
                   label + ':minimal_binary64_ceiling:' + str(j))
                stored.append(x)
                if p['weights'][j] == 0:
                    ck(coeff[j] == 0 and a == max(-cap,min(cap,nominal[j])), label + ':zero_weight_coordinate')
            charge = sum((c*(u-a) for c,u,a in zip(coeff,caps,stored)), F(0))
            ck(ret['action_exact'] == list(map(str,stored)) and 0 <= charge <= allowance <= F(before['balance_exact']),
               label + ':actual_stored_charge')
            ck(F(ret['charge_exact']) == charge and ret['balance_before_exact'] == before['balance_exact']
               and F(ret['balance_after_exact']) == F(before['balance_exact']) - charge, label + ':debit_record')
            ck(ret['early_close_refund_exact'] == '0' and ret['physical_execution_observed'] is False
               and ret['owner_writes'] == 0 and ret['execution_semantics'] ==
               'constant while active until close; gate off refractory; +U outside', label + ':external_hold_contract')
            predicted.update(cursor_exact=str(now), balance_exact=str(F(before['balance_exact'])-charge),
                             prepaid_spent_exact=str(F(before['prepaid_spent_exact'])+charge),
                             issued_segments=before['issued_segments']+1, pending=deepcopy(ret), completed=False)
            if 'legacy_compatibility_returned' in row:
                legacy += 1
                ck(all(ret[k] == row['legacy_compatibility_returned'][k] for k in
                       ('action','action_exact','nominal_exact','projection','coefficient_upper_exact','allowance_exact',
                        'charge_exact','balance_before_exact','balance_after_exact')), label + ':legacy_saved_record_equality')
            if p['name'] == 'zero_caps':
                ck(F(before['initial_balance_exact']) > 0 and charge == 0 and all(x == 0 for x in stored), label + ':zero_caps_distinct')
            if p['name'] == 'zero_balance':
                ck(F(before['initial_balance_exact']) == 0 and charge == 0 and stored == caps, label + ':zero_balance_upper_action')
            if group == 'finite':
                ck(charge > 0, label + ':finite_positive_prepayment')
        else:
            ck(row['operation'] == 'close', label + ':operation_known')
            pending = before['pending']; stop = F(row['input']['stop_exact'])
            ck(pending is not None and type(row['input']['segment']) is int
               and row['input']['segment'] == pending['segment'] and stop == expected_stops[group], label + ':frozen_stop_identity')
            start, end = F(pending['start_exact']), F(pending['latest_stop_exact'])
            ck(start <= stop <= end, label + ':stop_within_prepaid_interval')
            expected = dict(segment=pending['segment'], start_exact=pending['start_exact'], stop_exact=str(stop),
                            latest_stop_exact=pending['latest_stop_exact'], charge_exact=pending['charge_exact'],
                            refund_exact='0', balance_exact=before['balance_exact'], early_stop=stop < end,
                            physical_execution_observed=False, owner_writes=0)
            ck(ret == expected, label + ':close_without_any_refund')
            predicted.update(cursor_exact=str(stop),closed_segments=before['closed_segments']+1,pending=None,
                             completed=stop == F(before['root_contract']['deadline_exact']))
            if stop == start:
                zero_closes += 1
                positive_zero_closes += int(F(pending['charge_exact']) > 0)
        ck(after == predicted, label + ':complete_transition_reconstruction')
        last[group] = after; counts[group][row['operation']] += 1
        for state in (before,after):
            seen_snapshots[json.dumps(state,sort_keys=True)] = True
    ck(sum(v['prepare'] for v in counts.values()) == sum(v['close'] for v in counts.values()) == 54,
       'all_54_prepare_close_pairs')
    ck(legacy == 18 and zero_closes == 9, 'legacy_and_zero_duration_coverage')
    ck(sum(k.startswith('fixed:') for k in counts) == 6 and sum(k.startswith('event:') for k in counts) == 6,
       'all_positive_duration_profiles')
    ck(last['finite']['cursor_exact'] == last['finite']['root_contract']['root_start_exact']
       and last['finite']['issued_segments'] == last['finite']['closed_segments'] == 2
       and last['finite']['completed'] is False, 'finite_limit_before_deadline_preserved')
    for item in index:
        if item['family'] == 'fixed_compatibility' and item['profile'] == 'zero_horizon':
            p = profiles['zero_horizon']; state = item['final']; interval = state['root_contract']['minimum_risk_interval']
            inspect_snapshot(state,p,1,interval,'zero_horizon_final')
            ck(item['accepted_prepares'] == item['accepted_closes'] == 0 and state['completed'] is True
               and state['pending'] is None and state['issued_segments'] == state['closed_segments'] == 0, 'zero_horizon_no_transition')
        else:
            if item['family'] == 'fixed_compatibility': group = 'fixed:' + item['profile']
            elif item['family'] == 'event_schedule': group = 'event:' + item['profile']
            else: group = {'future_start_after_early_close':'guards', 'input_and_return_alias_isolation':'alias',
                          'zero_time_close_retains_positive_prepaid_charge':'finite','finite_budget_two_zero_time_closes':'finite'}[item['id']]
            ck(item['final'] == last[group], 'profile_index_final:' + group)
            if 'accepted_prepares' in item:
                ck(item['accepted_prepares'] == counts[group]['prepare'] and item['accepted_closes'] == counts[group]['close'],
                   'profile_index_count:' + group)
            if 'total_prepaid_exact' in item:
                ck(F(item['total_prepaid_exact']) == F(item['final']['prepaid_spent_exact']), 'profile_index_charge:' + group)
    expected_rejects = set()
    for prefix, key in [('construct','constructor_rejections'),('idle','idle_prepare_rejections'),
                        ('close','pending_close_rejections'),('other','additional_rejections')]:
        expected_rejects.update(prefix + ':' + n for n in protocol[key])
    ck({r['id'] for r in rejects} == expected_rejects and len({r['id'] for r in rejects}) == 78, 'all_frozen_rejection_identities')
    for row in rejects:
        ck(row['status'] == 'rejected' and row['exception'] in ('ValueError','TypeError','ArithmeticError','OverflowError'),
           row['id'] + ':ordinary_validation_rejection')
        ck(row['before'] == row['after'], row['id'] + ':complete_rejection_atomicity')
        if row['before'] is not None:
            if row['id'] in ('other:zero_horizon_prepare','other:zero_horizon_close'):
                state=row['before']; inspect_snapshot(state,profiles['zero_horizon'],256,
                    state['root_contract']['minimum_risk_interval'],row['id'])
                ck(state['issued_segments'] == state['closed_segments'] == 0 and state['pending'] is None,
                   row['id'] + ':zero_horizon_initial_state')
            else:
                ck(json.dumps(row['before'],sort_keys=True) in seen_snapshots,row['id'] + ':observed_valid_state')
    return dict(accepted_prepares=54,accepted_closes=54,ordinary_rejections=78,record_rows=108,
                zero_duration_closes=zero_closes,positive_prepaid_zero_duration_closes=positive_zero_closes,
                legacy_compatibility_records=legacy,profile_index_rows=17,record_groups=len(counts))

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--artifact',required=True); parser.add_argument('--output',required=True)
    args=parser.parse_args(); out=Path(args.output); out.mkdir(parents=True,exist_ok=False)
    result={'schema':'hcsn-event-hold-saved-record-readback-v2','scientific_replays':0,'candidate_imports':0,
            'numerical_primitive_calls':0,'physical_execution_observed':False,'owner_writes':0,
            'all_hcsn_blockers_closed':False,'trust_boundary':['previously_qualified_floor_interval','previously_qualified_gradient_coefficients']}
    try:
        data=Path(args.artifact).read_bytes(); ck(len(data)==142215 and sha(data)==ARTIFACT_SHA,'original_artifact_identity')
        files=readzip(data); manifest=js(files['MANIFEST.json'])['files']
        ck(set(manifest)==set(files)-{'MANIFEST.json'},'manifest_exact_coverage')
        for name,meta in manifest.items(): ck(meta==dict(bytes=len(files[name]),sha256=sha(files[name])),'manifest:'+name)
        ck(sha(files['RUN_FROZEN_V1.py'])==WRAPPER_SHA and sha(files['SOURCE_INPUT.zip'])==INPUT_SHA,'wrapper_and_input_identities')
        source=readzip(files['SOURCE_INPUT.zip']); ck(sha(source['EVENT_HOLD_SOURCE_FREEZE.json'])==FREEZE_SHA,'exact_original_freeze')
        frozen=js(source['EVENT_HOLD_SOURCE_FREEZE.json'])['files']
        ck(len(frozen)==8 and set(source)==set(frozen)|{'EVENT_HOLD_SOURCE_FREEZE.json'},'eight_source_set')
        for n,digest in frozen.items(): ck(sha(source[n])==digest,'source:'+n)
        for n in ('SOURCE_BEFORE.json','SOURCE_AFTER.json'): ck(js(files[n])==frozen,'science_source_map:'+n)
        outer=dict(frozen,**{'EVENT_HOLD_SOURCE_FREEZE.json':FREEZE_SHA})
        for n in ('WRAPPER_SOURCE_BEFORE.json','WRAPPER_SOURCE_AFTER.json'): ck(js(files[n])==outer,'wrapper_source_map:'+n)
        summary=js(files['SUMMARY.json']); wrapper=js(files['WRAPPER_RECEIPT.json']); limits=js(files['CHILD_LIMITS.json'])
        original_checks=js(files['CHECKS.json']); ck(len(original_checks)==3380 and all(x['passed'] is True for x in original_checks),'all_original_checks_passed')
        ck(summary['status']=='passed' and summary['assertions']==summary['passed_assertions']==3380,'original_scientific_status')
        ck(summary['counters']==js(source['EVENT_HOLD_PROTOCOL.json'])['planned_execution_counts'],'frozen_call_counts_exact')
        ck(wrapper['science_entries']==wrapper['science_process_submissions']==1 and wrapper['exit_code']==0
           and wrapper['source_freeze_sha256']==FREEZE_SHA and wrapper['source_archive_sha256']==INPUT_SHA,'single_original_scientific_entry')
        ck(wrapper['science_entry_evidence']==dict(name='SOURCE_BEFORE.json',sha256=sha(files['SOURCE_BEFORE.json'])),'source_entry_evidence')
        for k,v in [('cpu_seconds',[120,120]),('address_space_bytes',[536870912,536870912]),('file_size_bytes',[67108864,67108864])]:
            ck(limits['observed_'+k]==limits['observed_'+k+'_after']==v,'actual_child_limit_before_after:'+k)
        ck(limits['before_qualifier_import'] is True and limits['limits_verified'] is True and limits['post_qualifier_finally_reached'] is True,
           'limits_precede_scientific_import')
        ck(wrapper['child_limits_sha256']==sha(files['CHILD_LIMITS.json']) and wrapper['limits_after_verified'] is True,'limit_receipt_identity')
        ck(wrapper['requested_child_wall_seconds']==140 and wrapper['requested_provider_wall_seconds']==180
           and wrapper['directory_budget_bytes']==268435456 and len(data)<33554432,'distinct_wall_directory_artifact_limits')
        for key in ('physical_execution_observed','posterior_weighted_policy_qualification','all_hcsn_blockers_closed'):
            ck(summary[key] is False,'scientific_scope:'+key)
        ck(all(summary[k]==0 for k in ('original_gradient_panel_reexecutions','independent_quadrature_calls','actual_stopping_time_observations','sampled_paths','time_steps','owner_writes')),
           'no_unreported_science_or_owner_execution')
        result.update(audit_records(files,source),status='passed',artifact_sha256=ARTIFACT_SHA,artifact_bytes=len(data),
                      scientific_assertions=3380,scientific_wall_seconds=summary['wall_seconds'],scientific_cpu_seconds=summary['cpu_seconds'],
                      saved_record_checks=len(checks),child_cpu_seconds=[120,120],child_address_space_bytes=[536870912,536870912],
                      child_per_file_bytes=[67108864,67108864],provider_artifact_aggregate_limit_bytes=33554432,
                      peak_rss_kib_linux=limits['peak_rss_kib_linux'],source_freeze_sha256=FREEZE_SHA,
                      verifier_sha256=sha(Path(__file__).read_bytes()))
        for n in ('SUMMARY.json','CHILD_LIMITS.json','WRAPPER_RECEIPT.json','MANIFEST.json','PROFILES_INDEX.json'):
            (out/n).write_bytes(files[n])
    except Exception:
        result.update(status='failed',saved_record_checks=len(checks),failure=traceback.format_exc())
        raise
    finally:
        (out/'READBACK_VERIFICATION.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
        (out/'READBACK_CHECKS.json').write_text(json.dumps(checks,sort_keys=True,indent=2)+'\n')
        print(json.dumps(result,sort_keys=True))

if __name__=='__main__': main()

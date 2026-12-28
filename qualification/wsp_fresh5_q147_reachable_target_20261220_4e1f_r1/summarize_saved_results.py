"""Saved-result reporting only: no NumPy, Actor, solver, RN or value DP."""
from pathlib import Path
from fractions import Fraction as F
import gzip, hashlib, json, shutil

HOME = Path('/home/agent/wsp_literature_deliveries_20261220')
WORK = Path('/workspace/scratch/4e1fca64878e')
EVENT = HOME/'fresh5_q147_fixed_candidate_validation_execution_r1'
PRIOR = HOME/'fresh5_q147_quantized_lp_execution_r1'
P1 = WORK/'fresh5_q147_quantized_lp_preparation_20261220_r1'
P2 = WORK/'fresh5_q147_fixed_candidate_validation_preparation_20261220_r1'
R2 = HOME/'fresh5_q147_fixed_candidate_validation_review_r1'

def read(path):
    b = Path(path).read_bytes()
    return json.loads(gzip.decompress(b) if str(path).endswith('.gz') else b)

def identity(path):
    b = Path(path).read_bytes()
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)+'\n').encode()
    with Path(path).open('xb') as f: f.write(raw)
    assert Path(path).read_bytes() == raw

def aggregate(records, baseline):
    rows = [rec['laws'][law][baseline] for rec in records for law in ('independent', 'learned')]
    roots = [F(r['root_delta_exact']) for r in rows]
    return {'worlds': len(records),
        'state_law_values': sum(r['positive']+r['zero']+r['negative'] for r in rows),
        'state_law_positive': sum(r['positive'] for r in rows),
        'state_law_zero': sum(r['zero'] for r in rows),
        'state_law_negative': sum(r['negative'] for r in rows),
        'minimum_state_delta_exact': str(min(F(r['minimum_exact']) for r in rows)),
        'maximum_state_delta_exact': str(max(F(r['maximum_exact']) for r in rows)),
        'root_positive': sum(v > 0 for v in roots), 'root_zero': sum(v == 0 for v in roots),
        'root_negative': sum(v < 0 for v in roots),
        'worlds_with_any_positive_root': sum(any(F(r['laws'][law][baseline]['root_delta_exact']) > 0
                                      for law in ('independent', 'learned')) for r in records),
        'mean_over_world_law_roots_exact': str(sum(roots, F(0))/len(roots)),
        'root_worst_exact': str(min(roots)), 'laws_are_not_independent_samples': True}

def main():
    rp = EVENT/'run/RESULT.json'
    assert identity(rp) == {'bytes': 34094, 'sha256': 'c3ad3fa852973c3be3fabed3b5119a9a57c2c9c18a08546e590f7d147167712d'}
    result, prior = read(rp), read(PRIOR/'run/RESULT.json')
    owner, oldowner = read(P2/'claim/OWNER_RESULT.json'), read(P1/'claim/OWNER_RESULT.json')
    detail = read(EVENT/'run/private/COMPLETE_ACTOR_VALUE_RESULT.private.json.gz')
    assert result['accepted'] is owner['scientific_acceptance'] is True and prior['accepted'] is False
    assert result['terminal_identity_closure_passed'] is True and all(detail['gates'].values())
    assert owner['exit_code'] == 0 and owner['child_launch_count'] == 1
    point = PRIOR/'run/private/CANDIDATE_FROZEN.private.json.gz'
    assert identity(point) == {'bytes': 162027, 'sha256': '939b31f355c84f9ec7ab25ab64572f0f62a2737e6295526b6e59968f9ef00aff'}
    worlds = detail['world_summaries']; assert len(worlds) == 49
    domains = {'all49': worlds, 'old33': worlds[:33], 'exposed_fresh16': worlds[33:]}
    aggregates = {domain: {base: aggregate(rows, base)
                    for base in ('parent', 'reference', 'r3', 'f64_326b', 'f32_576')}
                  for domain, rows in domains.items()}
    for name in ('r3', 'f32_576'): assert aggregates['all49'][name]['state_law_negative'] == 0
    assert aggregates['all49']['f32_576']['state_law_positive'] == 560
    costs = {}
    for name, res, own in [('first_attempt', prior, oldowner), ('independent_validation', result, owner)]:
        costs[name] = {'scientific_accepted': res['accepted'], 'LP_calls': res['cost']['HiGHS_LP_calls'],
            'Actor_predictions': res['cost']['Actor_calls'], 'candidate_DPs': res['cost']['fresh_value_passes'],
            'complete_child_CPU_seconds': own['complete_child_user_system_CPU_seconds'],
            'owner_CPU_seconds_before_receipt': own['owner_CPU_seconds_before_receipt'],
            'owner_wall_to_reaped_exit_seconds': own['launch_to_reaped_exit_wall_seconds_before_receipt']}
    costs['cumulative'] = {'LP_calls': 1, 'complete_candidates': 1, 'Q_RN_conversions': 147,
        'Actor_predictions': 20592, 'candidate_DPs': 98,
        'complete_child_CPU_seconds': sum(costs[x]['complete_child_CPU_seconds'] for x in costs),
        'sum_separate_owner_wall_intervals_seconds': sum(costs[x]['owner_wall_to_reaped_exit_seconds'] for x in costs),
        'preparation_Library_and_between_event_waits_not_in_these_intervals': True}
    costs['pre_owner_optional_time_command_failure'] = {'exit_code': 127, 'actual_owner_or_scientific_calls': 0,
        'external_full_owner_process_timer_available': False, 'actual_owner_complete_child_accounting_retained': True}
    pub = EVENT/'public'; pub.mkdir(mode=0o700, exist_ok=False)
    forward_counts = {domain: {base: sum(r['changed_actions_vs_'+base] for r in detail['forward_reports']
                            if domain == 'all49' or r['domain'] == ('old33' if domain == 'old33' else 'fresh5_exposed16'))
                            for base in ('R3', '576')} for domain in domains}
    summary = {'schema': 'wsp.same939b.accepted.public.v1', 'candidate': identity(point),
        'first_attempt': {'result': identity(PRIOR/'run/RESULT.json'), 'scientific_accepted': False,
            'reason': 'Original Actor source-pin interface rejected extra locator key before Actor/DP.'},
        'independent_validation': {'result': identity(rp), 'scientific_accepted': True,
            'protocol_sha256': result['protocol_sha256'],
            'source_manifest_sha256': read(R2/'PROTOCOL_FROZEN.json')['source_manifest_pin']['sha256'],
            'terminal_immutable_source_input_runtime_closure': True},
        'gates': detail['gates'], 'aggregates': aggregates, 'stratified': detail['stratified_comparisons'],
        'selected_root_deltas_exact': detail['selected_fresh_root_deltas'],
        'selected_root_deltas_display': {law: {base: float(F(v)) for base, v in row.items()}
                                       for law, row in detail['selected_fresh_root_deltas'].items()},
        'old_selected_root_delta_exact': detail['original_old_selected_root_delta_exact'],
        'changed_action_counts': forward_counts, 'fixed_output_word_changes': detail['fixed_output_changed_words'],
        'violation_counts': detail['violation_counts'], 'counts': result['cost'], 'cost_accounting': costs,
        'no_new_scientific_calls_in_this_report': True,
        'limitations': ['All49 worlds already exposed; no fresh OOS or current-Trader claim.',
            'Only original two endpoint laws; no new continuum-law DP or guarantee.',
            'F32-representable Q storage executed by original F64 Actor, not all-F32 network.',
            'Nondecreasing against R3/576 does not remove all losses against parent.',
            'Sufficient fixed-witness LP and L-infinity proxy are not global NDU optimality.',
            'No production model, trading state or native owner artifact changed by this event.']}
    save(pub/'AGGREGATE_RESULT_PUBLIC.json', summary)
    save(pub/'COST_ACCOUNTING_PUBLIC.json', costs)
    source = read(R2/'SOURCE_MANIFEST_R1.json')['files']; public_files = {}
    for name, pin in source.items():
        path = Path(pin['path']); assert identity(path) == {k: pin[k] for k in ('bytes', 'sha256')}
        if path.is_relative_to(P2): relative = 'source/validation/'+str(path.relative_to(P2))
        elif path.is_relative_to(P1): relative = 'source/original_attempt/'+str(path.relative_to(P1))
        else: relative = 'source/upstream/'+path.name
        dest = pub/relative
        if dest.exists(): assert dest.read_bytes() == path.read_bytes()
        else: dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(path, dest)
        public_files[relative] = identity(dest)
    copies = {'MATHEMATICAL_CONTRACT_R2_ZH.md': P1/'MATHEMATICAL_CONTRACT_R2_ZH.md',
        'INDEPENDENT_VALIDATION_METHOD_ZH.md': P2/'IMPLEMENTATION_AND_BUDGET_ZH.md',
        'MINIMAL_LOADER_INTERFACE.diff': R2/'MINIMAL_LOADER_INTERFACE.diff',
        'ARTIFICIAL_ADAPTER_QUALIFICATION.json': P2/'preparation/ARTIFICIAL_ADAPTER_QUALIFICATION_R1.json',
        'RETAINED_ORIGINAL_16CASE_QUALIFICATION.json': P1/'preparation/ARTIFICIAL_EXTENSION_QUALIFICATION_R3.json',
        'PRIOR_FAILED_ATTEMPT_REPORT_ZH.md': PRIOR/'public/REPORT_ZH.md',
        'PRIOR_FAILED_AGGREGATE_RESULT.json': PRIOR/'public/AGGREGATE_RESULT_PUBLIC.json',
        'SOURCE_PIN_INTERFACE_FAILURE_PUBLIC.json': PRIOR/'public/SOURCE_PIN_INTERFACE_FAILURE_PUBLIC.json',
        'summarize_saved_results.py': Path(__file__)}
    for name, path in copies.items(): shutil.copyfile(path, pub/name)
    save(EVENT/'PUBLIC_SOURCE_IDENTITY.private.json', public_files)
    print(json.dumps({'public_root': str(pub), 'aggregates': aggregates,
                      'changed_action_counts': forward_counts, 'costs': costs}, sort_keys=True))

if __name__ == '__main__': main()

"""Independent source/pin/metadata review; no H/Q decoding or author imports."""
from pathlib import Path
import ast, datetime, hashlib, json, os, time

WS = Path('/workspace/scratch/4f65de059a71')
BASE = WS / 'owner_inputs/bp4_shared_representation_preparation'
OUT = Path(__file__).resolve().parent / 'initial_review_v2'
PIN = 'fdbaeecbea3a1b026ed2e96a7b610757c125a32802a0ebfa586a5f503b59f2ae'
KEY = 'wsp4f65-bp4-shared-H-clock-independent-static-review-20261221-v2'

def require(ok, message):
    if not ok:
        raise ValueError(message)

def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())

def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + '\n').encode()

def main():
    cpu = time.process_time(); wall = time.monotonic()
    OUT.mkdir(exist_ok=False)
    save(OUT / 'CLAIM.json', encoded(dict(review_key=KEY, protocol_sha256=PIN,
        no_scientific_launch=True, no_author_imports=True, automatic_retry=False)))
    verified = []
    def check(pin):
        path = Path(pin['path'])
        require(path.is_absolute() and path.is_file() and not path.is_symlink(), 'regular input')
        raw = path.read_bytes()
        require(len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256'], 'pin ' + str(path))
        verified.append(dict(path=str(path), bytes=len(raw), sha256=pin['sha256']))
        return raw
    path = BASE / 'PROTOCOL_FOR_REVIEW.json'
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PIN and len(raw) == 210812, 'review protocol')
    p = json.loads(raw)
    require(p['review_complete'] is False and not Path(p['execution_root']).exists(), 'scientific key unused')
    require(len(p['source_pins']) == 11 and len(p['all_input_pins']) == 563 and len(p['control_dependency_pins']) == 101, 'complete pin counts')
    for pin in list(p['source_pins'].values()) + p['all_input_pins'] + p['control_dependency_pins'] + [p['Python_binary']]:
        check(pin)
    for name, pin in p['source_pins'].items():
        source = Path(pin['path']).read_bytes()
        ast.parse(source, filename=name)
        save(OUT / 'source_snapshot' / name, source)
    for name in ['PROTOCOL_FOR_REVIEW.json', 'METHOD_FOR_REVIEW_ZH.md', 'SUPPORT_BINDING.json',
                 'CONTROL_SOURCE_PROVENANCE.json', 'run_once.py.ADAPTATION.diff', 'entry.py.ADAPTATION.diff',
                 'qualify_ranges.py', 'qualification_v1/RESULT.json']:
        save(OUT / 'frozen_snapshot' / name, (BASE / name).read_bytes())
    support = json.loads(check(p['support_binding']))
    roles = support['input_roles']
    before = json.loads(check(roles['BASELINE_CASES']))
    after = json.loads(check(roles['FACTORIAL_CASES']))
    old = json.loads((WS / 'owner_inputs/bp4_belief_q_factorial_preparation/SUPPORT_BINDING.json').read_bytes())
    source_lookup = {x['path']: x for x in p['all_input_pins']}
    require(len(source_lookup) == 563, 'unique input names')
    require(len(before) == len(after) == len(support['cases']) == len(old['cases']) == 177, '177 complete ordered cases')
    require([x['ordinal'] for x in support['cases']] == list(range(177)), 'case ordinal bijection')
    require(len({x['case_id'] for x in support['cases']}) == 177, 'case ID bijection')
    baseline_root = WS / 'owner_inputs/b49_fixed177_value_preparation/execution_v1/worker'
    factor_root = WS / 'owner_inputs/bp4_belief_q_factorial_preparation/execution_v1/worker'
    original_inventory = {x['name']: x for x in json.loads(check(roles['INPUT_BINDING']))['inventory']}
    metadata_checks = hidden_bindings = reference_bindings = 0
    for a, b, c, d in zip(before, after, support['cases'], old['cases'], strict=True):
        for field in ('ordinal', 'case_id', 'states', 'root', 'source_group_key'):
            require(a[field] == b[field] == c[field] == d[field], 'same support ' + field)
        require(a['world_input'] == b['world_input'] == c['world'] == d['world'], 'same original world')
        require({k: original_inventory[c['world']['name']][k] for k in ('name', 'bytes', 'sha256')} == c['world'], 'original member bytes')
        require(type(c['states']) is int and c['states'] > 0 and type(c['root']) is int and 0 <= c['root'] < c['states'], 'valid row axes')
        h = dict(a['baseline_H48']); h['path'] = str(baseline_root / h['path'])
        require(c['H48'] == h and h['rows'] == c['states'] and h['record_bytes'] == 384 and h['uncompressed_bytes'] == 384*c['states'], 'same-call hidden identity')
        require(source_lookup[h['path']] == h, 'hidden frozen pin')
        hidden_bindings += 1
        for law in ('independent', 'learned'):
            q = dict(b['reference_tables'][law]); q['path'] = str(factor_root / q['path'])
            require(c['reference_Q'][law] == q and source_lookup[q['path']] == q, 'law-specific saved Q identity')
            reference_bindings += 1
        metadata_checks += 1
    require(sum(x['states'] for x in support['cases']) == 76984, 'full states')
    factor = json.loads(check(roles['FACTORIAL_RESULT']))
    require(factor['scientific_completed'] is True and factor['counts']['reference_Q_legal_values'] - factor['counts']['constant_STOP_identity_checks'] == 424364, 'nonSTOP decoding count')
    review = json.loads(check(p['upstream_review']))
    require(review['review_status'] == 'PASS_SAVED_FACTORIAL_SUBSTITUTION', 'upstream independent review')
    require(review['author_parent_sha256'] == roles['FACTORIAL_PARENT']['sha256'] and review['author_worker_sha256'] == roles['FACTORIAL_RESULT']['sha256'] and review['protocol_sha256'] == roles['FACTORIAL_PROTOCOL']['sha256'], 'upstream identities')
    source_ast = ast.parse((BASE / 'source/contract.py').read_bytes())
    expected_call = next(n.value for n in source_ast.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'EXPECTED' for t in n.targets))
    expected = {k.arg: ast.literal_eval(k.value) for k in expected_call.keywords}
    require(expected == p['expected_counts'], 'protocol and source exact counts')
    require(expected['hidden_F64_values_checked'] == 76984*48 and expected['uncompressed_hidden_bytes'] == 76984*384, 'hidden work')
    require(expected['saved_Q_table_rows'] == 2*76984 and expected['mask_Q_None_checks'] == 2*76984*5, 'law/action work')
    require(expected['interval_updates'] == 2*424364 and expected['state_partition_assignments'] == 2*76984 and expected['mapping_files'] == 2*177, 'partition work')
    origins = json.loads((BASE / 'CONTROL_SOURCE_PROVENANCE.json').read_bytes())
    require(len(origins) == 6, 'complete reused-control provenance')
    for origin in origins:
        before_raw = check(origin['original']); after_raw = check(origin['copy'])
        name = Path(origin['copy']['path']).name
        if origin['unchanged']:
            require(before_raw == after_raw, 'unchanged helper ' + name)
        elif name == 'run_once.py':
            require(before_raw.replace(b'FAILED_OR_INCOMPLETE_FACTORIAL', b'FAILED_OR_INCOMPLETE_REPRESENTATION') == after_raw, 'parent status-only delta')
        elif name == 'entry.py':
            require(before_raw.replace(b'wsp.bp4-factorial.worker-entry.v1', b'wsp.bp4-representation.worker-entry.v1') == after_raw, 'entry schema-only delta')
        else:
            raise ValueError('unexpected control delta')
    qualification = json.loads(check(p['helper_qualification']))
    require(qualification['status'] == 'PASS_HAND_COMPUTED_REPRESENTATION_CASE' and qualification['synthetic_states'] == 3 and qualification['rejected_invalid_group_inputs'] == 4 and qualification['rejected_terminal_cases'] == 6 and qualification['real_H_or_Q_rows_read'] == 0, 'saved qualification')
    require(qualification['per_law_H_summary']['necessary_uniform_error_lower_bound_exact'] == '1' and qualification['per_law_H_tick_summary']['necessary_uniform_error_lower_bound_exact'] == '0' and qualification['joint_H_tick_summary']['necessary_uniform_error_lower_bound_exact'] == '1', 'saved hand case expected values')
    free = os.statvfs(BASE)
    result = dict(review_status='PASS_STATIC_PROTOCOL', protocol_sha256=PIN,
        scientific_key=p['scientific_key'], review_key=KEY, blockers=[],
        pins=dict(source=11, input=563, control_dependency=101, Python=1), source_ASTs=11,
        metadata_case_joins=metadata_checks, same_call_H48_bindings=hidden_bindings, law_specific_saved_Q_bindings=reference_bindings,
        reused_helper_original_byte_equalities=4, parent_and_entry_deltas='only terminal status/schema strings',
        expected_counts=expected, author_saved_qualification='3 synthetic states, 4 invalid-group and 6 invalid-terminal cases; not replayed',
        mathematics=[
          'For each legal action within a complete-input equivalence class, triangle inequality gives maximum absolute fitting error at least half the exact max-minus-min range.',
          'The joint-law range is the union of the two per-law target sets for the same fixed input/action; it constrains a common law-unconditioned scoring head, not a law-conditioned policy.',
          'Full 384-byte keys use equality, not SHA equality. The (parent group, original tick) partition refines the exact-byte partition, so each target interval is contained and the global maximum cannot increase.',
          'Different masks are filtered per action and do not impose equal action choices. A positive target-fitting bound does not prove no common safe action; a zero necessary bound does not prove a feasible constrained linear head.',
          'Signed zero is retained in the byte key. This possibly finer partition can weaken a bound for numerical functions but cannot create a false collision bound.'
        ],
        control_scope='Typed exact count keys for both entry and worker; ordinary nonnegative integers; durable single claim; original parent limits/reap; pin recheck; complete result only after all export and refinement checks; failures retain unknown partial consumption.',
        limits=p['limits'], unused_scientific_output=not Path(p['execution_root']).exists(),
        observed_free_bytes=free.f_bavail*free.f_frsize, required_free_bytes=134217728,
        own_work=dict(author_source_imports=0, real_H_F64_decodes=0, real_Q_Fraction_decodes=0, grouping_or_ranges=0,
          new_DP_Actor_head_model_native_solver_training_calls=0, new_parameters=0,
          CPU_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-wall),
        scope='Preparation admission only. Final protocol flag transition still requires exact SHA binding. Actual ranges, group counts and scientific outcome are not yet known.',
        observed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    save(OUT / 'VERIFIED_PINS.json', encoded(verified))
    save(OUT / 'INDEPENDENT_REVIEW.json', encoded(result))
    r = (OUT / 'INDEPENDENT_REVIEW.json').read_bytes()
    print(json.dumps(dict(path=str(OUT / 'INDEPENDENT_REVIEW.json'), bytes=len(r), sha256=hashlib.sha256(r).hexdigest(), own_work=result['own_work'])))

if __name__ == '__main__':
    main()

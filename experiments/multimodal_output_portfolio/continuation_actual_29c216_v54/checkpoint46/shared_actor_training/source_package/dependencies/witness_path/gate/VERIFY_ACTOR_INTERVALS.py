#!/usr/bin/env python3
"""Unexecuted, conditional saved-arithmetic gate for one future DS actor.

No producer/reader/model imports, sqrt/isqrt, training or parameter updates.
Physical-source and target-free predictor admission are deliberately external.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import time

SOURCE = 'bfd3251a1fb672b9f5cb050958ac1d72be603da9eb8ac137340faaf9e2aa6758'
SCHEMA = 'ndu.shared-actor.saved-interval-gate.input.v1'
P, CASH, GAMMA = F(1, 2000), F(1, 16), F(4, 5)
K, GRID, PMIN = (F(-1, 16), F(1)), 1 << 72, F(1171, 268435456)
INPUT_CAP, OUTPUT_CAP = 32 << 20, 16 << 20
FEATURE_CAP, RATIONAL_BITS = 1 << 20, 16384
SHARES = ('U', 'TA', 'IV')
TABLES = ('baseline', 'proposal', 'optimal')
PREREQUISITES = ('producer_normal', 'producer_result', 'producer_receipt',
    'independent_reader_result', 'root_actual_admission', 'visible_feature_contract',
    'actor_source_and_parameter_manifest', 'actor_inference_saved_records')
COUNT = {'relations': 0, 'nodes': 0, 'actions': 0, 'risk_points': 0, 'variance_pairs': 0}
DEADLINE = None


def require(ok, message):
    COUNT['relations'] += 1
    if DEADLINE is not None and time.monotonic() >= DEADLINE:
        raise TimeoutError('Fixed 120-second mathematical work deadline')
    if not ok:
        raise ValueError(message)


def fields(value, names, message):
    require(type(value) is dict and set(value) == set(names), message)


def bounded(x):
    require(type(x) is F and abs(x.numerator).bit_length() <= RATIONAL_BITS
        and x.denominator.bit_length() <= RATIONAL_BITS, 'Bounded exact rational')
    return x


def integer(text):
    require(type(text) is str and 1 <= len(text) <= 5000, 'Finite decimal text')
    minus = text[:1] == '-'
    digits = text[1:] if minus else text
    require(bool(digits) and all('0' <= c <= '9' for c in digits)
        and (len(digits) == 1 or digits[0] != '0')
        and not (minus and digits == '0'), 'Canonical signed decimal')
    result = 0
    for pos in range(0, len(digits), 9):
        chunk = digits[pos:pos + 9]
        result = result * (10 ** len(chunk)) + int(chunk)
        require(result.bit_length() <= RATIONAL_BITS, 'Integer bit cap')
    return -result if minus else result


def rat(value):
    fields(value, ('n', 'd'), 'Rational has only n,d')
    n, d = integer(value['n']), integer(value['d'])
    require(d > 0, 'Positive rational denominator')
    x = bounded(F(n, d))
    require(x.numerator == n and x.denominator == d, 'Reduced original rational')
    return x


def integer_text(n):
    if n == 0:
        return '0'
    sign, n = ('-', -n) if n < 0 else ('', n)
    chunks = []
    while n:
        n, remainder = divmod(n, 1000000000)
        chunks.append(remainder)
    return sign + str(chunks[-1]) + ''.join('%09d' % x for x in reversed(chunks[:-1]))


def wire(x):
    x = bounded(x)
    return {'n': integer_text(x.numerator), 'd': integer_text(x.denominator)}


def interval(value):
    fields(value, ('lo', 'hi'), 'Interval has only lo,hi')
    lo, hi = rat(value['lo']), rat(value['hi'])
    require(lo <= hi, 'Ordered interval')
    return lo, hi


def outward(lo, hi):
    lo, hi = bounded(lo), bounded(hi)
    require(lo <= hi, 'Ordered new outward interval')
    lower = F((lo.numerator * GRID) // lo.denominator, GRID)
    upper = -F(((-hi).numerator * GRID) // hi.denominator, GRID)
    return bounded(lower), bounded(upper)


def clipped(value):
    lo, hi = max(value[0], K[0]), min(value[1], K[1])
    require(lo <= hi, 'Nonempty intersection with independently proved box')
    return lo, hi


def risk_point(p, values, proof, h, beta):
    COUNT['risk_points'] += 1
    require(COUNT['risk_points'] <= 162 and len(p) in (2, 16)
        and len(p) == len(values), 'Fixed finite risk-point count')
    require(all(K[0] <= v <= K[1] for v in values), 'Risk operands in proved box')
    mu = bounded(sum((a * b for a, b in zip(p, values)), F(0)))
    # Different implementation from both centered and second-moment parent loops.
    variance = F(0)
    for i in range(len(p)):
        for j in range(i + 1, len(p)):
            COUNT['variance_pairs'] += 1
            variance = bounded(variance + p[i] * p[j] * (values[i] - values[j]) ** 2)
    require(COUNT['variance_pairs'] <= 19440, 'Pairwise variance operation cap')
    operand = bounded(1 + variance / h)
    sl, sh = interval(proof)
    require(1 <= sl <= sh and bounded(sl * sl) <= operand <= bounded(sh * sh)
        and (sl * GRID).denominator == (sh * GRID).denominator == 1
        and (sh == sl if sl * sl == operand else sh - sl == F(1, GRID)),
        'Saved outward sqrt verified by squares, without finding a root')
    return outward(mu + h * beta * (1 - sh), mu + h * beta * (1 - sl))


def risk(p, children, proof, h, beta):
    fields(proof, ('lower', 'upper'), 'Both saved child-endpoint sqrt witnesses')
    require(sum(p) == 1 and min(p) > 0, 'Normalized positive law')
    low = risk_point(p, [x[0] for x in children], proof['lower'], h, beta)
    high = risk_point(p, [x[1] for x in children], proof['upper'], h, beta)
    return clipped(outward(low[0], high[1]))


def weighted_majorant(p, errors, lower_ratio, upper_ratio):
    """Exact maximum over bounded simplex weights; no new risk evaluation."""
    require(len(p) == len(errors) and sum(p) == 1 and min(p) > 0
        and 0 <= lower_ratio <= 1 <= upper_ratio and min(errors) >= 0,
        'Finite error-weight polytope')
    weights = [bounded(lower_ratio * x) for x in p]
    remaining = bounded(1 - sum(weights, F(0)))
    for i in sorted(range(len(p)), key=lambda j: (-errors[j], j)):
        addition = min(remaining, bounded((upper_ratio - lower_ratio) * p[i]))
        weights[i] = bounded(weights[i] + addition)
        remaining = bounded(remaining - addition)
    require(remaining == 0 and sum(weights) == 1, 'Complete bounded-simplex fill')
    answer = bounded(sum((q * e for q, e in zip(weights, errors)), F(0)))
    require(min(errors) <= answer <= max(errors), 'Risk-weight error upper stays within sup bound')
    return answer


def hex_string(text, size):
    require(type(text) is str and len(text) == size * 2
        and all(c in '0123456789abcdef' for c in text), 'Canonical hexadecimal bytes')
    return bytes.fromhex(text)


def digest(text):
    hex_string(text, 32)
    return text


def atom(i):
    return [2 * ((i >> (3 - j)) & 1) - 1 for j in range(4)]


def action_set(node, fees):
    t, k, history = node['remaining_flows'], node['remaining_resets'], node['history']
    cash, entry = rat(node['cash']), node['entry_paid']
    require(type(t) is int and t in (0, 1, 2) and type(k) is int and k in (0, 1)
        and type(entry) is bool and type(history) is list and len(history) <= 3 and 0 <= cash <= CASH,
        'Exact visible finite resource state')
    for item in history:
        require(type(item) is list and len(item) in (1, 4), 'Typed finite history entry')
        if len(item) == 1:
            require(item == ['reset'], 'Only an actual reset history token')
        else:
            require(item[0] == 'flow' and type(item[1]) is str and item[1] in SHARES
                and type(item[2]) is int and 0 <= item[2] < 16
                and type(item[3]) is list and len(item[3]) == 4
                and all(type(x) is int for x in item[3]) and item[3] == atom(item[2]),
                'Strict share/atom/four-sign history, rejecting bool integer aliases')
    first = [['flow', 'U', i, atom(i)] for i in (0, 15)]
    root = node['key'] == 'root' and history == [] and (t, k) == (2, 1)
    second = (t, k) == (1, 1) and len(history) == 1 and history[0] in first
    reset = ((t, k) == (1, 0) and len(history) == 2
             and history[0] in first and history[1] == ['reset'])
    d, e = (P if t else F(0)), (F(0) if entry else P)
    require(cash - d >= fees['emit'], 'Original Stop must remain feasible')
    shares = ('U',) if root else SHARES if second or reset else ()
    if not (t and cash - d - fees['flow'] - e >= (P if t == 2 else F(0)) + fees['emit']):
        shares = ()
    acts = ['stop'] + ['flow:' + a for a in shares]
    if second and cash - d - P >= P + fees['emit']:
        acts.append('reset')
    return tuple(acts)


def read_regular(path, cap):
    before = path.stat(follow_symlinks=False)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
            'Bounded single-link regular evidence file')
    with path.open('rb') as f:
        raw = f.read(cap + 1)
    after = path.stat(follow_symlinks=False)
    token = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_nlink,
                       s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(len(raw) == before.st_size and len(raw) <= cap and token(before) == token(after),
            'Whole evidence bytes and stable metadata')
    return raw


def evidence(prerequisites, root):
    fields(prerequisites, PREREQUISITES, 'Eight separately preserved prerequisite originals')
    rows = []
    for name in PREREQUISITES:
        pin = prerequisites[name]
        fields(pin, ('path', 'bytes', 'sha256'), 'Complete prerequisite descriptor')
        rel = pin['path']
        require(type(rel) is str and rel and not rel.startswith('/')
            and len(rel.encode('utf-8')) <= 512
            and all(p not in ('', '.', '..') for p in rel.split('/')), 'Explicit relative evidence path')
        require(type(pin['bytes']) is int and 0 < pin['bytes'] <= 16 << 20, 'Small prerequisite byte cap')
        path = root / rel
        require(path.resolve().is_relative_to(root.resolve()), 'No evidence-root escape')
        raw = read_regular(path, 16 << 20)
        require(len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == digest(pin['sha256']),
                'Complete prerequisite identity; not semantic admission by hash alone')
        rows.append({'name': name, **pin})
    return rows


def row_gate(row, row_index, aliases):
    fields(row, ('index', 'fees', 'nodes'), 'Complete finite row')
    require(type(row['index']) is int and row['index'] == row_index, 'Fixed row index')
    fields(row['fees'], ('root', 'emit', 'refine', 'flow'), 'Original same-path tariff')
    fees = {k: rat(v) for k, v in row['fees'].items()}
    require(all(0 <= x <= CASH for x in fees.values()) and fees['emit'] > 0
        and fees['refine'] > 0 and fees['flow'] == fees['refine'] + 4 * P, 'Fixed tariff identities')
    require(type(row['nodes']) is list and 1 <= len(row['nodes']) <= 211, 'Finite complete row node cap')
    nodes, actions, child_maps, incoming = {}, {}, {}, {}
    for node in row['nodes']:
        fields(node, ('key', 'identity', 'history', 'remaining_flows', 'remaining_resets',
            'cash', 'entry_paid', 'hard', 'children', 'p', 'tables', 'critic_Q',
            'visible_feature_hex'), 'Complete normalized node; no silent extra fields')
        key = node['key']
        require(type(key) is str and 1 <= len(key.encode('utf-8')) <= 512
            and key not in nodes, 'Unique bounded node key')
        digest(node['identity']); bounded(rat(node['hard']))
        require(0 <= rat(node['hard']) <= 1, 'Original exact hard quality')
        nodes[key] = node
    require('root' in nodes and nodes['root']['history'] == []
        and nodes['root']['remaining_flows'] == 2 and nodes['root']['remaining_resets'] == 1
        and nodes['root']['entry_paid'] is False
        and rat(nodes['root']['cash']) == CASH - fees['root'], 'Original root and common cash')
    for key, node in nodes.items():
        COUNT['nodes'] += 1
        require(COUNT['nodes'] <= 422, 'Two-row node cap')
        acts = action_set(node, fees); actions[key] = acts
        COUNT['actions'] += len(acts)
        require(COUNT['actions'] <= 452, 'All Stop and every legal flow/reset action cap')
        fields(node['children'], [a for a in acts if a != 'stop'], 'Every and only legal continuation')
        child_maps[key] = {'stop': ()}
        for a in acts:
            if a == 'stop':
                continue
            kids = node['children'][a]
            require(type(kids) is list and len(kids) == (1 if a == 'reset' else 16)
                and len(set(kids)) == len(kids), 'Complete distinct action children')
            child_maps[key][a] = tuple(kids)
            d = P if node['remaining_flows'] else F(0)
            e = F(0) if node['entry_paid'] else P
            for i, kid in enumerate(kids):
                require(kid in nodes and kid != 'root', 'Every actual non-root child exists')
                child = nodes[kid]
                incoming[kid] = incoming.get(kid, 0) + 1
                flow = a.startswith('flow:')
                expected_history = node['history'] + ([['flow', a[5:], i, atom(i)]] if flow else [['reset']])
                require(child['history'] == expected_history
                    and child['remaining_flows'] == node['remaining_flows'] - int(flow)
                    and child['remaining_resets'] == node['remaining_resets'] - int(not flow)
                    and child['entry_paid'] is (True if flow else node['entry_paid'])
                    and rat(child['cash']) == rat(node['cash']) - d - (fees['flow'] + e if flow else P),
                    'Exact history/rank/cash/entry successor; reset does not erase resources')
        flows = [a for a in acts if a.startswith('flow:')]
        if flows:
            require(type(node['p']) is list and len(node['p']) == 16, 'All actual law coordinates')
            p = tuple(rat(x) for x in node['p'])
            require(sum(p) == 1 and min(p) >= PMIN, 'Normalized law and frozen support lower bound')
        else:
            require(node['p'] is None, 'No unconsumed law at a Stop-only node')
    require(set(incoming) == set(nodes) - {'root'} and all(x == 1 for x in incoming.values()),
            'Complete unique-history finite tree, no orphan or merged state')
    order = sorted(nodes, key=lambda k: nodes[k]['remaining_flows'] + nodes[k]['remaining_resets'])
    values = {table: {} for table in TABLES}
    q_tables = {table: {} for table in TABLES}
    for key in order:
        node, acts = nodes[key], actions[key]
        d = P if node['remaining_flows'] else F(0)
        e = F(0) if node['entry_paid'] else P
        fields(node['tables'], TABLES, 'Separate own baseline, own proposal and all-options tables')
        for table in TABLES:
            record = node['tables'][table]
            fields(record, ('value', 'risk') if table == 'optimal' else ('choice', 'value', 'risk'),
                   'Exact table fields')
            fields(record['risk'], [a for a in acts if a.startswith('flow:')], 'All flow square witnesses')
            before, net = {}, {}
            for action in acts:
                kids = child_maps[key][action]
                require(all(k in values[table] for k in kids), 'Same-table children first')
                if action == 'stop':
                    q = outward(rat(node['hard']) - fees['emit'], rat(node['hard']) - fees['emit'])
                elif action == 'reset':
                    lo, hi = values[table][kids[0]]
                    q = outward(lo - P, hi - P)
                else:
                    p = tuple(rat(x) for x in node['p'])
                    lo, hi = risk(p, [values[table][k] for k in kids], record['risk'][action], F(1,4), F(1,2))
                    q = outward(GAMMA * (lo - fees['flow']) - e, GAMMA * (hi - fees['flow']) - e)
                before[action] = q
                net[action] = outward(q[0] - d, q[1] - d)
            if table == 'optimal':
                want = clipped(outward(max(q[0] for q in before.values()) - d,
                                       max(q[1] for q in before.values()) - d))
            else:
                require(record['choice'] in acts, 'Actual selected action is feasible')
                want = clipped(net[record['choice']])
            require(interval(record['value']) == want, 'Complete own/optimal outward recursion')
            values[table][key], q_tables[table][key] = want, net
    loss, baseline_regret, proposal_regret, details = {}, {}, {}, []
    for key in order:
        node, acts = nodes[key], actions[key]
        old, chosen = node['tables']['baseline']['choice'], node['tables']['proposal']['choice']
        own = values['baseline'][key]; qb = q_tables['baseline'][key]; qo = q_tables['optimal'][key]
        trivial = len(acts) == 1
        if trivial:
            require(old == chosen == 'stop' and node['critic_Q'] is None and node['visible_feature_hex'] is None,
                    'Trivial Stop-only nodes require no pretend actor or infinite margin')
            zeta = delta = local_regret = F(0)
            eta, errors, margin, safe = None, None, None, True
        else:
            fields(node['critic_Q'], acts, 'All actual predictor action scores')
            pred = {a: rat(v) for a, v in node['critic_Q'].items()}
            feature = node['visible_feature_hex']
            require(type(feature) is str and 0 < len(feature) <= 2 * FEATURE_CAP and len(feature) % 2 == 0,
                    'Complete bounded visible feature bytes')
            feature_bytes = hex_string(feature, len(feature) // 2)
            alias = (feature_bytes, acts)
            signature = (chosen, tuple(pred[a] for a in acts))
            require(alias not in aliases or aliases[alias] == signature,
                    'Identical visible bytes and mask have identical deterministic predictions')
            aliases[alias] = signature
            eta = max(pred.values()) - pred[chosen]
            errors = {a: max(abs(pred[a] - qb[a][0]), abs(pred[a] - qb[a][1])) for a in acts}
            # The same baseline action has exact advantage zero, regardless of interval width.
            margin = F(0) if chosen == old else qb[chosen][0] - own[1]
            safe = margin >= 0
            zeta = max(F(0), -margin)
            delta = max(F(0), max(q[1] for q in qb.values()) - own[0])
            local_regret = max(F(0), max(q[1] for q in qo.values()) - qo[chosen][0])
        def propagated(table, action):
            kids = child_maps[key][action]
            if action.startswith('flow:'):
                p = tuple(rat(x) for x in node['p'])
                return GAMMA * weighted_majorant(p, [table[k] for k in kids], F(15,32), F(49,32))
            return table[kids[0]] if action == 'reset' else F(0)
        loss[key] = bounded(zeta + propagated(loss, chosen))
        baseline_regret[key] = bounded(delta + max(propagated(baseline_regret, a) for a in acts))
        proposal_regret[key] = bounded(local_regret + propagated(proposal_regret, chosen))
        details.append({'key': key, 'baseline_choice': old, 'proposal_choice': chosen,
            'trivial_stop_only': trivial, 'certified_nonnegative_advantage': safe,
            'advantage_basis': 'trivial_stop' if trivial else 'exact_baseline_action_identity'
                               if chosen == old else 'independent_interval_difference',
            'baseline_Q_margin_lower': None if margin is None else wire(margin),
            'actor_gap': None if eta is None else wire(eta),
            'critic_error_bounds': None if errors is None else {a: wire(x) for a, x in errors.items()},
            'local_shortfall_upper': wire(zeta), 'cumulative_shortfall_upper': wire(loss[key]),
            'baseline_optimal_regret_upper': wire(baseline_regret[key]),
            'proposal_optimal_regret_upper': wire(proposal_regret[key])})
    roots = {t: clipped(outward(values[t]['root'][0] - fees['root'], values[t]['root'][1] - fees['root'])) for t in TABLES}
    return {'root_intervals': roots, 'loss': loss['root'], 'baseline_regret': baseline_regret['root'],
            'proposal_regret': proposal_regret['root'], 'details': details}


def check(data, evidence_root):
    fields(data, ('schema', 'source_manifest_sha256', 'prerequisites', 'rows', 'initial'), 'Complete gate input')
    require(data['schema'] == SCHEMA and data['source_manifest_sha256'] == SOURCE,
            'Only this frozen fixed-W DS graph')
    pins = evidence(data['prerequisites'], evidence_root)
    require(type(data['rows']) is list and len(data['rows']) == 2, 'Both fixed requests')
    aliases = {}
    rows = [row_gate(row, i, aliases) for i, row in enumerate(data['rows'])]
    fields(data['initial'], TABLES, 'All three fixed-mu initial enclosures')
    initials = {}
    for table in TABLES:
        record = data['initial'][table]
        fields(record, ('risk', 'value'), 'Initial saved square witnesses and value')
        value = risk((F(1,2), F(1,2)), [r['root_intervals'][table] for r in rows],
                     record['risk'], F(1,2), F(1,4))
        require(interval(record['value']) == value, 'Same fixed-mu initial risk on own row values')
        initials[table] = value
    loss = weighted_majorant((F(1,2), F(1,2)), [r['loss'] for r in rows], F(47,64), F(81,64))
    gain_lower = max(initials['proposal'][0] - initials['baseline'][1], -loss)
    gain_upper = initials['proposal'][1] - initials['baseline'][0]
    require(gain_lower <= gain_upper, 'Direct intervals and proved policy bound agree')
    regret_direct = initials['optimal'][1] - initials['proposal'][0]
    require(regret_direct >= 0, 'No negative full-class regret')
    regret = min(regret_direct, weighted_majorant((F(1,2), F(1,2)),
        [r['proposal_regret'] for r in rows], F(47,64), F(81,64)))
    return {'schema': 'ndu.shared-actor.saved-interval-gate.result.v1',
        'status': 'CONDITIONAL_ARITHMETIC_RELATIONS_PASSED',
        'source_manifest_sha256': SOURCE, 'prerequisite_raw_pins': pins,
        'physical_source_admission_established_here': False,
        'target_free_model_execution_qualified_here': False,
        'shared_feature_determinism_relations_checked': True,
        'trained_actor_or_generalization_claimed': False,
        'new_roots_models_codecs_native_calls': 0, 'sqrt_or_isqrt_calls': 0,
        'independent_saved_rational_arithmetic_executed': True,
        'initial': {t: {'lo': wire(x[0]), 'hi': wire(x[1])} for t, x in initials.items()},
        'candidate_minus_baseline': {'lo': wire(gain_lower), 'hi': wire(gain_upper)},
        'strict_value_improvement_if_external_premises_hold': gain_lower > 0,
        'all_nodes_nonnegative_advantage_if_external_premises_hold': all(
            d['certified_nonnegative_advantage'] for r in rows for d in r['details']),
        'finite_class_regret_upper': wire(regret),
        'risk_weight_majorants_use_complete_simplex_and_frozen_ratio_bounds': True,
        'row_diagnostics': [r['details'] for r in rows], 'counts': dict(COUNT)}


def parse(raw):
    def no_float(_):
        raise ValueError('Only exact integer/rational JSON, no floats or nonfinite literals')
    def obj(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                raise ValueError('Duplicate JSON key')
            d[k] = v
        return d
    return json.loads(raw.decode('utf-8'), parse_float=no_float, parse_constant=no_float,
                      object_pairs_hook=obj)


def write_once(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode('utf-8')
    if len(raw) > OUTPUT_CAP:
        raise ValueError('Output byte cap')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    global DEADLINE
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True, type=Path)
    ap.add_argument('--evidence-root', required=True, type=Path)
    ap.add_argument('--output', required=True, type=Path)
    args = ap.parse_args()
    start = time.monotonic(); DEADLINE = start + 120
    resource.setrlimit(resource.RLIMIT_CPU, (90, 120))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (OUTPUT_CAP, OUTPUT_CAP))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    def work_alarm(_signum, _frame):
        raise TimeoutError('Work deadline')
    signal.signal(signal.SIGALRM, work_alarm)
    signal.setitimer(signal.ITIMER_REAL, 120)
    require(args.output.is_absolute() and args.input.is_absolute() and args.evidence_root.is_absolute(),
            'Explicit absolute input, evidence and fresh output paths')
    args.output.mkdir(mode=0o700, parents=False, exist_ok=False)
    fd = os.open(args.output.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    result, code, input_pin = None, 1, None
    try:
        raw = read_regular(args.input, INPUT_CAP)
        input_pin = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        data = parse(raw)
        result = check(data, args.evidence_root)
        result['input'] = input_pin
        code = 0
    except BaseException as exc:
        result = {'schema': 'ndu.shared-actor.saved-interval-gate.failure.v1',
            'status': 'FAILED_NO_POLICY_ADMISSION', 'error_type': type(exc).__name__,
            'error': str(exc)[:2000], 'counts': dict(COUNT),
            'input': input_pin,
            'partial_result_is_not_acceptance': True}
    finally:
        # A hard absolute close cannot be swallowed by ordinary failure preservation.
        signal.signal(signal.SIGALRM, lambda _s, _f: os._exit(124))
        signal.setitimer(signal.ITIMER_REAL, max(0.001, start + 150 - time.monotonic()))
        DEADLINE = None
        if result is not None:
            result['elapsed_before_close_seconds'] = time.monotonic() - start
            write_once(args.output / ('RESULT.json' if code == 0 else 'FAILED_PREFIX.json'), result)
        signal.setitimer(signal.ITIMER_REAL, 0)
    return code


if __name__ == '__main__':
    raise SystemExit(main())

"""Bounded cached fixed-677d breakpoint closure. Prepared, not author-executed."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import types
from fractions import Fraction as F

SCHEMA = 'hepta.fixed677d.cached-breakpoint.v2'
DOMAINS = ('public_history', 'actor_feature')
TASKS = {1: 3, 2: 3, 3: 1, 5: 1}
MAX_CALLS, MAX_STEPS, MAX_BITS, MAX_TEMP = 264, 32, 512, 2048
D = 3377596642099200000
H, S, GRID = 1024 * D, 1 << 202, 1 << 192
CURRENT = '677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8'
FLOOR_CENTER = '95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2'
PYTHON = '/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12'
PIN_SHA = {
    "source.original.py": "5c45b94074d1b2373ec11c6770affab137776a301ab3c4430681c352f6e53535",
    "interval_core.original.py": "bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a",
    "mapping.original.json": "f01eab5190e4ce0cb02c93e6f3cdd02776dae1f02f566969fc92e2e2d05067e5",
    "EXP_INTERVALS.json": "d4a1d088e9751f9e53cab7303b76308c65e41ad3ebb3a58ea6b2ae8cbb99fc5c",
    "ZERO_CERTIFICATES.json": "78d9cb9896405ab5d5807df32b17f45753888dcde06f03d5e54ef3f77e5549b1",
    "FINAL_CERTIFICATES.json": "4391c102426bd8e2c2e7da132feef47ad58671ced9c8bb5140b5a88be0d6b8cd",
    "baseline_interval.original.json": "3169ae2efc665aa76467292fe8291ed5e1195bceb935cfdf9d11cc0920555bd1",
    "input.original.json": "c87f35493e7290bf148420df62aa44d9f27727ba3dad7df26a230709720ee641",
    "RESULT.json": "9500a08025d63319afc8bc051385b4c65aed9cb74e2d6e1e78e034979ea7b4e8",
    "RECEIPT.json": "ff5833c10c382fa437015ed11c0c68777aa0e5026757add94e2a796cd5a3dfde",
    "ARTIFACT_MANIFEST.json": "0894f9ed69f9d054f60e2013fbaf0bcc20bcf84b15fd124bbbad312b1bfb87c5"
}
CAPS = {
    "source.original.py": 49152,
    "input.original.json": 16384,
    "operator.original.py": 45549,
    "interval_core.original.py": 8862,
    "mapping.original.json": 261403,
    "exp_cache.original.json": 79338,
    "old_zero.original.json": 140985,
    "old_final.original.json": 142928,
    "baseline_interval.original.json": 1400,
    "old_input.original.json": 62071,
    "old_result.original.json": 7542,
    "old_receipt.original.json": 1476,
    "old_manifest.original.json": 2588,
    "ADMISSION.json": 32768,
    "REPLAY.json": 65536,
    "SEARCH.jsonl": 2097152,
    "CERTIFICATES.json": 1048576,
    "RESULT.json": 65536,
    "RECEIPT.json": 32768,
    "ARTIFACT_MANIFEST.json": 16384
}
COPY_NAMES = {
    'source.original.py': 'operator.original.py',
    'interval_core.original.py': 'interval_core.original.py',
    'mapping.original.json': 'mapping.original.json',
    'EXP_INTERVALS.json': 'exp_cache.original.json',
    'ZERO_CERTIFICATES.json': 'old_zero.original.json',
    'FINAL_CERTIFICATES.json': 'old_final.original.json',
    'baseline_interval.original.json': 'baseline_interval.original.json',
    'input.original.json': 'old_input.original.json',
    'RESULT.json': 'old_result.original.json',
    'RECEIPT.json': 'old_receipt.original.json',
    'ARTIFACT_MANIFEST.json': 'old_manifest.original.json',
}
O = E = B = None


def boot_need(ok, message):
    if not ok:
        raise ValueError(message)


def read0(path, cap, wanted):
    p = Path(path).absolute()
    boot_need(not any(q.is_symlink() for q in (p, *p.parents)), 'no symlink input')
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        boot_need(stat.S_ISREG(a.st_mode) and 0 < a.st_size <= cap, 'bounded regular input')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(cap + 1)
        b = os.fstat(fd)
        boot_need((a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns, a.st_ctime_ns)
                  == (b.st_dev, b.st_ino, b.st_size, b.st_mtime_ns, b.st_ctime_ns),
                  'input unchanged')
        boot_need(len(raw) == a.st_size and hashlib.sha256(raw).hexdigest() == wanted,
                  'exact input size and SHA')
        return raw
    finally:
        os.close(fd)


def module(raw, name):
    mod = types.ModuleType(name)
    mod.__file__ = name + '.py'
    exec(compile(raw, mod.__file__, 'exec'), mod.__dict__)
    return mod


def native(value):
    return O.json_value(value)


def guarded_binary(fn, a, b):
    for q in (a, b):
        O.guard(type(q) is F, 'Fraction operand type')
        if max(abs(q.numerator).bit_length(), q.denominator.bit_length()) > MAX_BITS:
            raise O.Limited('512-bit normalized operand budget')
    n = max(abs(q.numerator).bit_length() for q in (a, b))
    d = max(q.denominator.bit_length() for q in (a, b))
    if max(2*n+1, 2*d+1, n+d+1) > MAX_TEMP:
        raise O.Limited('2048-bit temporary budget')
    return fn(a, b)


def configure_operator(raw, wall0, cpu0):
    global O, B
    O = module(raw, '_frozen_dual_operator_v1')
    O.MAX_DP_CALLS = MAX_CALLS
    O.MAX_BITS, O.MAX_WORK = MAX_BITS, 8000000
    O.CAPS, O.MAX_OUTPUT, O.SCHEMA = CAPS, 4 << 20, SCHEMA
    B = O.Budget()
    B.wall0, B.cpu0 = wall0, cpu0
    O.B = B
    # Operator bodies stay unchanged; wrappers only add temporary-bit checks.
    for name in ('add', 'sub', 'mul', 'div'):
        original = getattr(O, name)
        setattr(O, name, lambda a, b, fn=original: guarded_binary(fn, a, b))
    return O.configure()


def lattice(q, denominator, label):
    value = O.mul(q, F(denominator))
    O.need(value.denominator == 1, label)
    return value.numerator


def occupancy(cert):
    menus = cert['relaxed_D16_counts']
    return [F(k, 16) if h == 0 else F(menus[0][(h-1)//2]*k, 512)
            for h, row in enumerate(menus) for k in row]



def primal(block, lower, upper, x, origin):
    O.need(len(x) == 45 and all(F(0) <= q <= 1 for q in x), '45 occupancies')
    for rr in block['equal']:
        O.need(O.total(O.mul(coefficient, x[j]) for j, coefficient in rr['terms']) == rr['rhs'], 'all original primal equalities')
    for rr in block['greater']:
        if rr['kind'] == 'minmass':
            O.need(O.total(O.mul(coefficient, x[j]) for j, coefficient in rr['terms']) >= rr['rhs'], 'all original minimum masses')
    means = [O.total(O.mul(q, v) for q, v in zip(row, x)) for row in block['quality']]
    residuals = [O.sub(q, k) for q, k in zip(means, block['kappa'])]
    quality_rows = [r for r in block['greater'] if r['kind'] == 'quality']
    O.need(len(quality_rows) == 4 and {r['modality'] for r in quality_rows} == set(range(4)),
           'all four original quality rows')
    for rr in quality_rows:
        O.need(O.sub(O.total(O.mul(coefficient, x[j]) for j, coefficient in rr['terms']), rr['rhs']) == residuals[rr['modality']],
               'direct original quality-row residual')
    lo = O.total(O.mul(c, v) for c, v in zip(lower, x))
    hi = O.total(O.mul(c, v) for c, v in zip(upper, x))
    O.need(0 < lo <= hi <= 1 and all(0 <= q <= 1 for q in means), 'physical ranges')
    return {'origin': origin, 'occupancy': x, 'cost_interval': [lo, hi],
            'quality_means': means, 'floor_residuals': residuals,
            'all_original_P0_rows_checked': True,
            'all_four_floors': all(q >= 0 for q in residuals), 'neural_realization': None}


def stored_certificate(raw, block, lower, upper):
    cert = {k: raw[k] for k in ('domain', 'context', 'relaxed_D16_counts')}
    for key in ('equal_y', 'greater_lambda', 'quality_lambda', 'node_minima'):
        cert[key] = [O.rat(q) for q in raw[key]]
    cert['value'] = O.rat(raw['value'])
    O.need(cert['domain'] == block['domain'] and cert['context'] == block['context'],
           'saved certificate role')
    O.need(len(cert['quality_lambda']) == 4 and cert['quality_lambda'][0] == 0
           and all(0 <= q <= 65536 for q in cert['quality_lambda']), 'saved lambda domain')
    O.verify_dual_and_witness(block, lower, upper, cert)
    O.need(native(cert) == raw, 'all saved certificate fields')
    return cert


def line(cert, block, lower, upper, modality):
    p = primal(block, lower, upper, occupancy(cert), 'extreme_D16_oracle')
    a = p['cost_interval'][0]
    g = O.sub(block['kappa'][modality], p['quality_means'][modality])
    lattice(a, S, 'extreme cost on 1/S')
    lattice(g, H, 'extreme quality residual on 1/H')
    lam = cert['quality_lambda'][modality]
    O.need(all(q == 0 for k, q in enumerate(cert['quality_lambda']) if k != modality),
           'only frozen quality row')
    O.need(O.add(a, O.mul(lam, g)) == cert['value'], 'exact line and dual')
    return {'certificate': cert, 'primal': p, 'A': a, 'g': g, 'lambda': lam}


def packed_dual(cert):
    # Lossless complete original dual, in original E-row then F-row order.
    from math import lcm
    values = cert['equal_y'] + cert['greater_lambda']
    den = 1
    for q in values:
        den = lcm(den, q.denominator)
        O.need(den.bit_length() <= 285, 'one-root dual common denominator bound')
    table, indices = [], []
    for q in values:
        n = lattice(q, den, 'lossless common-denominator dual')
        O.need(abs(n).bit_length() <= 320, 'dual numerator bound')
        if n not in table:
            table.append(n)
        indices.append(table.index(n))
    O.need(len(table) <= 47 and len(indices) in (63, 78), 'fixed DP dual dictionary bound')
    cut = len(cert['equal_y'])
    return {'denominator': str(den), 'numerators': [str(n) for n in table],
            'equal_indices': indices[:cut], 'greater_indices': indices[cut:],
            'value': cert['value'], 'quality_lambda': cert['quality_lambda'],
            'occupancy_denominator': 512,
            'occupancy_numerators': [lattice(q, 512, 'full extreme occupancy') for q in occupancy(cert)]}



def admission(spec, data_root, out):
    global E
    from math import lcm
    O.need(spec['schema'] == SCHEMA + '.input' and spec['current'] == CURRENT
           and spec['floor_center'] == FLOOR_CENTER, 'fixed current and old floors')
    O.need(spec['max_new_DP'] == MAX_CALLS and spec['max_intersections_per_task'] == MAX_STEPS
           and spec['max_new_exp'] == 0 and spec['max_new_log'] == 5
           and spec['quality_tasks'] == [[c, m] for c, m in TASKS.items()],
           'unchanged bounded schedule')
    O.need(set(spec['files']) == set(PIN_SHA) and spec['output_caps'] == CAPS,
           'exact input/output namespace')
    raw, doc = {}, {}
    for name, wanted in PIN_SHA.items():
        pin = spec['files'][name]
        O.need(pin['path'] == name and pin['sha256'] == wanted, 'fixed flat input pin')
        O.need(type(pin['bytes']) is int and pin['bytes'] == CAPS[COPY_NAMES[name]],
               'literal bound for every consumed old original')
        data = O.read_file(Path(data_root) / name, pin['bytes'], wanted)
        O.need(len(data) == pin['bytes'] and O.identity(data)['computed_git_object'] == pin['git_blob'],
               'actual original bytes and Git identity')
        raw[name] = data
        out.save(COPY_NAMES[name], data)
        if name.endswith('.json'):
            doc[name] = O.parsed(data)
    receipt, result = doc['RECEIPT.json'], doc['RESULT.json']
    O.need(receipt['status'] == result['status'] == 'BOUNDED_DUAL_MENU_COMPLETE'
           and receipt['exit_code'] == 0 and result['finite_menu_complete']
           and result['final_bounds_complete'], 'completed pinned v1 evidence')
    O.need(receipt['source']['sha256'] == PIN_SHA['source.original.py']
           and receipt['input']['sha256'] == PIN_SHA['input.original.json'],
           'prior execution source/input identity')
    old_manifest = doc['ARTIFACT_MANIFEST.json']
    entries = {r['name']: r for r in old_manifest['files']}
    O.need(len(entries) == 13 and old_manifest['manifest_excludes_itself'], 'old exact manifest shape')
    for name in PIN_SHA:
        if name != 'ARTIFACT_MANIFEST.json':
            O.need(entries[name] == {'name': name, **O.identity(raw[name])},
                   'every consumed original matches old manifest')
    mapping, cache = doc['mapping.original.json'], doc['EXP_INTERVALS.json']
    O.need(mapping['Q'] == 1 << 32 and mapping['center_q32_raw'] == 2662452046
           and len(mapping['variables']) == 360 and len(mapping['leaves']) == 584
           and len(mapping['equalities']) == 112 and len(mapping['greater_equal_inequalities']) == 392,
           'fixed original public matrix')
    O.need(cache['grid_bits'] == 192 and cache['center_q32_raw'] == mapping['center_q32_raw']
           and cache['core_sha256'] == PIN_SHA['interval_core.original.py']
           and len(cache['rows']) == 408, 'same complete saved exponent cache')
    table = {}
    for row in cache['rows']:
        reward = row['reward_q32_raw']
        O.need(type(reward) is int and reward not in table, 'unique reward key')
        nums = []
        for field in ('lower_grid_integer', 'upper_grid_integer'):
            word = row[field]
            O.need(type(word) is str and 0 < len(word) <= 60
                   and word == str(int(word)), 'bounded canonical grid word')
            nums.append(int(word))
        O.need(0 < nums[0] <= nums[1] <= GRID, 'positive saved exp interval')
        table[reward] = nums
    O.need(set(table) == {r['reward_q32_raw'] for r in mapping['leaves']},
           'all584 rewards covered by exactly408 cached intervals')
    lower, upper, common = [F(0)] * 360, [F(0)] * 360, 1
    for leaf in mapping['leaves']:
        chance = O.rat(leaf['chance'])
        O.need(chance in (F(1), F(1, 2)), 'unchanged physical chance')
        j, reward = leaf['variable'], leaf['reward_q32_raw']
        lo, hi = table[reward]
        lower[j] = O.add(lower[j], O.mul(chance, F(lo, GRID)))
        upper[j] = O.add(upper[j], O.mul(chance, F(hi, GRID)))
        for value in leaf['quality']:
            q = O.rat(value)
            O.need(0 <= q <= 1, 'saved rational quality range')
            common = lcm(common, q.denominator)
    for row in mapping['greater_equal_inequalities']:
        if row['kind'] == 'quality':
            common = lcm(common, O.rat(row['rhs']).denominator)
            for _, n, d in row['terms']:
                common = lcm(common, O.rat([n, d]).denominator)
    O.need(common == D and H == 1024*D and S == 1024*GRID, 'new exact denominator domain')
    E = module(raw['interval_core.original.py'], '_frozen_interval_core')
    O.need(E.BITS == 192 and E.LOG_TERMS == 96 and E.GRID == GRID, 'original bounded log constants')
    old_interval = doc['baseline_interval.original.json']
    x0 = [O.rat(q) for q in mapping['baseline_occupancy']]
    pl = O.div(O.total(O.mul(c, x) for c, x in zip(lower, x0)), F(8))
    pu = O.div(O.total(O.mul(c, x) for c, x in zip(upper, x0)), F(8))
    O.need(pl == O.endpoint(old_interval['partition_interval']['lower'])
           and pu == O.endpoint(old_interval['partition_interval']['upper']),
           'cached baseline partition exact; no exp or log replay')
    out.save_json('ADMISSION.json', {'schema': SCHEMA + '.admission',
        'consumed_originals': {n: O.identity(r) for n, r in raw.items()},
        'old_manifest_all_members_read_here': False, 'only11_needed_originals_read': True,
        'cached_rewards': 408, 'center_q32_raw': mapping['center_q32_raw'],
        'old_source_main_run_admit_coefficients_called': False,
        'new_exp_calls': 0, 'development_reads': 0, 'model_codec_actor_calls': 0,
        'D': str(D), 'H': str(H), 'S': str(S),
        'old_actual_carrier_is_not_this_v2_carrier': True})
    return mapping, lower, upper, old_interval, doc['ZERO_CERTIFICATES.json'], doc['FINAL_CERTIFICATES.json']



def initialize(mapping, lower, upper, zero_doc, final_doc, state, out):
    blocks, zeros = {}, {}
    for domain in DOMAINS:
        for c in range(8):
            block = O.split_matrix(mapping, domain, c)
            lo, hi = lower[45*c:45*c+45], upper[45*c:45*c+45]
            zero = stored_certificate(zero_doc['certificates'][domain][c], block, lo, hi)
            old = stored_certificate(final_doc['certificates'][domain][c], block, lo, hi)
            O.need(all(v == 0 for v in zero['quality_lambda']) and 0 < zero['value'] <= old['value'],
                   'verified positive zero start and old valid lower')
            m = TASKS.get(c)
            O.need(all(v == 0 for k, v in enumerate(old['quality_lambda']) if k != m),
                   'saved fixed single active modality')
            x0 = [O.rat(v) for v in mapping['baseline_occupancy'][45*c:45*c+45]]
            base = primal(block, lo, hi, x0, 'original_677d_baseline')
            O.need(base['all_four_floors'], 'baseline feasible for all original floors')
            for val in base['cost_interval']:
                lattice(val, S, 'baseline D16 cost grid')
            O.need(old['value'] <= base['cost_interval'][0], 'old bound versus feasible baseline')
            rec = {'domain': domain, 'context': c, 'modality': m,
                   'status': 'NOT_QUERIED_VALID_OLD_BOUND', 'best_dual': old,
                   'baseline_feasible': base, 'feasible': base, 'closure': None,
                   'new_queries_entered': 0, 'new_queries_verified_and_saved': 0}
            state['roots'][domain].append(rec)
            blocks[domain, c], zeros[domain, c] = block, zero
    state['admission_complete'] = True
    out.save_json('REPLAY.json', native({
        'all16_old_zero_and16_old_final_certificates_rechecked': True,
        'all_original_dual_columns': 32*45,
        'all16_baseline_occupancies_feasible': True,
        'all_baseline_quality_means': {d: [r['baseline_feasible']['quality_means']
                                         for r in state['roots'][d]] for d in DOMAINS},
        'new_DP_calls': B.dp_calls, 'new_exp_calls': B.exp_calls,
        'source_and_input_are_a_new_caller_not_a_relabelled_v1_run': True}))
    O.need(B.dp_calls == 0 and B.exp_calls == 0, 'no oracle or exp during saved replay')
    return blocks, zeros


def update_bound(rec, cert, p):
    O.need(cert['value'] <= rec['feasible']['cost_interval'][0], 'dual versus saved feasible primal')
    if cert['value'] > rec['best_dual']['value']:
        rec['best_dual'] = cert
    if p['all_four_floors'] and p['cost_interval'][1] < rec['feasible']['cost_interval'][1]:
        rec['feasible'] = p


def query(rec, block, lower, upper, lam, stage, iteration, out, bracket=None):
    O.need(0 <= lam <= 65536 and rec['new_queries_entered'] < 33, 'fixed one-root call range')
    B.clock()
    rec['new_queries_entered'] += 1
    weights = [F(0)] * 4
    weights[rec['modality']] = lam
    cert = O.propose_dual(block, lower, upper, weights)
    item = line(cert, block, lower, upper, rec['modality'])
    event = {'stage': stage, 'domain': rec['domain'], 'context': rec['context'],
             'iteration': iteration, 'call_id': B.dp_calls,
             'lambda': lam, 'A': item['A'], 'g': item['g'],
             'complete_dual_and_extreme_occupancy': packed_dual(cert),
             'all_original_columns_verified': True,
             'all_four_floors': item['primal']['all_four_floors']}
    if bracket is not None:
        O.need(cert['value'] <= bracket['old_common_value'], 'new minimum versus old lines')
        event['bracket'] = bracket
        event['branch'] = ('test_two_line_mixture' if cert['value'] == bracket['old_common_value']
                           else 'test_zero_slope' if item['g'] == 0
                           else 'replace_lower' if item['g'] > 0 else 'replace_upper')
    raw = O.canonical(native(event))
    if len(raw) > 7168:
        raise O.Limited('complete per-query publication record cap')
    out.log(native(event))
    rec['new_queries_verified_and_saved'] += 1
    item['call_id'] = B.dp_calls
    update_bound(rec, cert, item['primal'])
    return item


def close_root(rec, cert, p, closure):
    O.need(p['all_four_floors'], 'all four floors before closed status')
    O.need(p['cost_interval'][0] == cert['value'], 'exact full primal equals original dual')
    O.need(O.total(O.mul(l, r) for l, r in
                   zip(cert['quality_lambda'], p['floor_residuals'])) == 0,
           'all quality complementarity')
    O.need(rec['best_dual']['value'] <= cert['value'], 'no old valid bound above closure')
    rec.update(status='RATIONAL_LOWER_LP_CLOSED', best_dual=cert, feasible=p, closure=closure)


def try_root(rec, zero, block, lower, upper, out):
    zp = primal(block, lower, upper, occupancy(zero), 'saved_zero_extreme_D16')
    if zp['all_four_floors']:
        close_root(rec, zero, zp, {'kind': 'verified_saved_zero', 'new_DP': False})
        return
    m = rec['modality']
    if m is None:
        rec['status'] = 'UNKNOWN_FIXED_ROW_UNAVAILABLE'
        return
    left = line(zero, block, lower, upper, m)
    left['call_id'] = 'saved_zero'
    if left['g'] <= 0:
        rec['status'] = 'UNKNOWN_BRACKET'
        return
    right = query(rec, block, lower, upper, F(65536), 'high', 0, out)
    if right['g'] == 0:
        if right['primal']['all_four_floors']:
            close_root(rec, right['certificate'], right['primal'], {'kind': 'high_zero_slope'})
        else:
            rec['status'] = 'UNKNOWN_OTHER_FLOOR'
        return
    if right['g'] > 0:
        rec['status'] = 'UNKNOWN_BRACKET'
        return
    seen = set()
    for step in range(1, MAX_STEPS+1):
        O.need(left['g'] > 0 > right['g'] and left['lambda'] <= right['lambda'],
               'valid exact dual bracket')
        gapg = O.sub(left['g'], right['g'])
        db = lattice(gapg, H, 'intersection delta_b')
        O.need(0 < db <= 2*H, 'bounded non-dyadic denominator factor')
        lam = O.div(O.sub(right['A'], left['A']), gapg)
        O.need(left['lambda'] <= lam <= right['lambda'] and 0 <= lam <= 65536,
               'intersection inside fixed bracket')
        key = (lam.numerator, lam.denominator)
        if key in seen:
            rec['status'] = 'UNKNOWN_REPEATED_POINT'
            return
        seen.add(key)
        vleft = O.add(left['A'], O.mul(lam, left['g']))
        vright = O.add(right['A'], O.mul(lam, right['g']))
        O.need(vleft == vright, 'two old lines exactly intersect')
        bracket = {'left_call': left['call_id'], 'right_call': right['call_id'],
                   'old_common_value': vleft, 'delta_b': str(db)}
        new = query(rec, block, lower, upper, lam, 'intersection', step, out, bracket)
        value = new['certificate']['value']
        O.need(value <= vleft, 'new global minimum does not exceed a feasible old line')
        rec['last_intersection'] = {'lambda': lam, 'old_common_value': vleft,
                                   'new_dual_value': value,
                                   'left_call': left['call_id'], 'right_call': right['call_id'],
                                   'new_call': new['call_id'], 'delta_b': str(db)}
        if value == vleft:
            theta = O.div(O.sub(F(0), right['g']), gapg)
            O.need(0 < theta < 1, 'strict convex occupancy mixture')
            x = [O.add(O.mul(theta, a), O.mul(O.sub(F(1), theta), b))
                 for a, b in zip(left['primal']['occupancy'], right['primal']['occupancy'])]
            p = primal(block, lower, upper, x, 'same_lambda_two_extreme_occupancy_mixture')
            for q in x:
                lattice(q, 1024*db, 'mixed occupancy denominator')
            for q in p['quality_means']:
                lattice(q, H*db, 'mixed quality denominator')
            for q in p['cost_interval']:
                lattice(q, S*db, 'same-mixture lower/upper cost denominator')
            O.need(p['cost_interval'][0] == value, 'mixed lower cost equals new dual')
            if not p['all_four_floors']:
                rec['status'], rec['rejected_mixture'] = 'UNKNOWN_OTHER_FLOOR', p
                return
            close_root(rec, new['certificate'], p, {'kind': 'same_lambda_two_line_mixture',
                'theta': theta, 'lambda': lam, 'common_value': value, 'delta_b': str(db),
                'left_A_g': [left['A'], left['g']], 'right_A_g': [right['A'], right['g']],
                'left_occupancy': left['primal']['occupancy'],
                'right_occupancy': right['primal']['occupancy']})
            return
        if new['g'] == 0:
            if new['primal']['all_four_floors']:
                close_root(rec, new['certificate'], new['primal'], {'kind': 'queried_zero_slope'})
            else:
                rec['status'] = 'UNKNOWN_OTHER_FLOOR'
            return
        if new['g'] > 0:
            left = new
        else:
            right = new
    rec['status'] = 'UNKNOWN_ITERATION_CAP'



def aggregate(state):
    from math import gcd, lcm
    for domain in DOMAINS:
        rows = state['roots'][domain]
        O.need(len(rows) == 8, 'eight verified roots before global aggregation')
        lower, upper, common, factors = [], [], 8*S, []
        for rec in rows:
            lo, hi = rec['best_dual']['value'], rec['feasible']['cost_interval'][1]
            O.need(rec['feasible']['all_four_floors'] and 0 < lo <= hi <= 1,
                   'verified positive lower and same-law feasible upper')
            t = lcm(lo.denominator // gcd(lo.denominator, S),
                    hi.denominator // gcd(hi.denominator, S))
            O.need(1 <= t <= 2*H and (rec['context'] in TASKS or t == 1),
                   'one shared denominator factor per at-most-four active roots')
            common *= t
            O.need(common.bit_length() <= 497, 'full two-endpoint global denominator bound')
            factors.append(str(t))
            lower.append(lo)
            upper.append(hi)
        lo, hi = O.div(O.total(lower), F(8)), O.div(O.total(upper), F(8))
        lattice(lo, common, 'global lower common denominator')
        lattice(hi, common, 'global upper common denominator')
        width = O.sub(hi, lo)
        O.need(0 <= width <= 1 and max(lo.denominator.bit_length(), hi.denominator.bit_length(),
                                     width.denominator.bit_length()) <= 497,
               'positive global endpoints and width bounded')
        state['cost_bounds'][domain] = {'lower': lo, 'upper': hi, 'width': width,
            'root_factors': factors, 'common_denominator': str(common),
            'all_rational_lower_roots_closed': all(r['status'] == 'RATIONAL_LOWER_LP_CLOSED' for r in rows),
            'if_all_closed_remaining_gap_is_saved_exp_width_only':
                all(r['status'] == 'RATIONAL_LOWER_LP_CLOSED' for r in rows)}


def log_call(name, args, state):
    O.need(name in ('log_unit', 'log_positive') and B.log_calls < 5, 'only five allowed log entries')
    B.clock()
    B.log_calls += 1
    before = B.interval_work['log_terms']
    value = getattr(E, name)(*args, B.interval_work)
    B.tick(B.interval_work['log_terms'] - before)
    state['log_calls_returned'] += 1
    O.need(B.interval_work['log_terms'] <= 480 and B.exp_calls == 0, 'no new exponentials')
    B.clock()
    return value


def enclose_costs(mapping, old_interval, state):
    log_two = log_call('log_unit', (F(2),), state)
    center = F(mapping['center_q32_raw'], 1 << 32)
    oldlo, oldhi = (O.endpoint(old_interval['ce_interval'][key]) for key in ('lower', 'upper'))
    for domain in DOMAINS:
        cost = state['cost_bounds'][domain]
        lo, hi = cost['lower'], cost['upper']
        O.need(F(1, 8192) <= lo <= hi <= 1, 'original log partition domain')
        llog = log_call('log_positive', (lo, log_two), state)
        ulog = log_call('log_positive', (hi, log_two), state)
        ce_lower = O.sub(center, F(ulog[1], GRID))
        ce_upper = O.sub(center, F(llog[0], GRID))
        O.need(ce_lower <= ce_upper and oldlo <= ce_upper, 'same-objective CE enclosure')
        gap = O.sub(ce_upper, oldlo)
        state['CE_bounds'][domain] = {'lower': ce_lower, 'upper': ce_upper,
            'lower_log_interval': [F(v, GRID) for v in llog],
            'upper_log_interval': [F(v, GRID) for v in ulog],
            'old_actual_NN_interval': [oldlo, oldhi], 'actor_only_Q32_gain_upper': gap,
            'unquantized_gain_upper': O.add(gap, F(1, 1 << 32)),
            'relaxed_feasible_primal_is_not_neural_realization': True}
    state['bounds_complete'] = True


def run(spec, data_root, out, state):
    mapping, lower, upper, old_interval, zdoc, fdoc = admission(spec, data_root, out)
    blocks, zeros = initialize(mapping, lower, upper, zdoc, fdoc, state, out)
    for domain in DOMAINS:
        for rec in state['roots'][domain]:
            c = rec['context']
            state['active_task'] = {'domain': domain, 'context': c}
            try_root(rec, zeros[domain, c], blocks[domain, c],
                     lower[45*c:45*c+45], upper[45*c:45*c+45], out)
            finish = {'stage': 'root_complete', 'domain': domain, 'context': c,
                      'status': rec['status'], 'entered': rec['new_queries_entered'],
                      'verified_saved': rec['new_queries_verified_and_saved']}
            O.need(len(O.canonical(finish)) <= 1024, 'bounded root status record')
            out.log(finish)
    state['active_task'] = None
    state['menu_complete'] = True
    O.need(B.dp_calls <= 264 and B.exp_calls == 0, 'fixed total query budget')
    aggregate(state)
    enclose_costs(mapping, old_interval, state)
    state['status'] = 'BOUNDED_CACHED_BREAKPOINT_MENU_COMPLETE'


def main():
    wall0, cpu0 = time.monotonic(), time.process_time()
    boot_need(sys.version_info[:3] == (3, 12, 16) and sys.platform == 'linux', 'fixed Python profile')
    boot_need(sys.executable == PYTHON and sys.flags.isolated and sys.flags.no_site
              and sys.dont_write_bytecode and sys.stdout.write_through, 'required absolute -I-S-B-u argv')
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (160, 161))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, lambda _s, _f: os._exit(124))
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 175-(time.monotonic()-wall0)))
    boot_need(len(sys.argv) == 6, 'SOURCE sourceSHA INPUT inputSHA DATA_ROOT OUT')
    source_raw = read0(sys.argv[0], CAPS['source.original.py'], sys.argv[1])
    input_raw = read0(sys.argv[2], CAPS['input.original.json'], sys.argv[3])
    operator_raw = read0(Path(sys.argv[4]) / 'source.original.py', 65536, PIN_SHA['source.original.py'])
    environment = configure_operator(operator_raw, wall0, cpu0)
    spec = O.parsed(input_raw)
    O.need(spec['source_sha256'] == O.sha(source_raw) and spec['python'] == PYTHON,
           'source/input/absolute interpreter binding')
    O.need(Path(sys.argv[5]).absolute() != Path(sys.argv[4]).absolute(), 'new independent output')
    out = O.Output(sys.argv[5])
    state = {'schema': SCHEMA, 'status': 'UNKNOWN_NOT_STARTED', 'admission_complete': False,
        'menu_complete': False, 'bounds_complete': False, 'roots': {d: [] for d in DOMAINS},
        'cost_bounds': {}, 'CE_bounds': {}, 'log_calls_returned': 0, 'active_task': None,
        'new_exp_calls': 0, 'new_model_policy_or_weights': None, 'production_adopted': False,
        'true_exponential_optimum_is_exact_rational': False, 'shared_NN_optimum_computed': False}
    code = 0
    try:
        out.save('source.original.py', source_raw)
        out.save('input.original.json', input_raw)
        out.open_search()
        out.log({'schema': SCHEMA + '.search', 'maximum_new_DP_entries': 264,
                 'query_payload': 'complete original dual plus exact 45 extreme occupancies',
                 'fixed_order': ['public_history', 'actor_feature'], 'new_exp': 0})
        run(spec, sys.argv[4], out, state)
    except O.Limited as exc:
        state.update(status='UNKNOWN_RESOURCE_WITH_VERIFIED_PREFIX', error=str(exc))
    except Exception as exc:
        code = 1
        state.update(status='REJECTED_INPUT_OR_INTERNAL_ERROR',
                     error=type(exc).__name__ + ': ' + str(exc))
    finally:
        signal.signal(signal.SIGALRM, lambda _s, _f: os._exit(124))
        signal.setitimer(signal.ITIMER_REAL, max(0.001, 175-(time.monotonic()-wall0)))
        out.close_search()
        out.save_json('CERTIFICATES.json', native({'schema': SCHEMA + '.certificates',
            'roots': state['roots'], 'only_verified_completed_bounds_recorded': True,
            'feasible_fallback_is_retained': state['admission_complete'],
            'mixed_relaxation_not_neural_realization': True}))
        state['counters'] = B.record()
        state['counter_scopes'] = {'dp_calls': 'entered pinned propose_dual calls',
            'log_calls': 'entered new log wrapper calls',
            'log_calls_returned': 'fully returned log calls',
            'query_records': 'complete original dual and full extreme occupancy, verified then saved'}
        state['all_rational_lower_LPs_closed'] = state['menu_complete'] and all(
            r['status'] == 'RATIONAL_LOWER_LP_CLOSED' for d in DOMAINS for r in state['roots'][d])
        report = {k: v for k, v in state.items() if k != 'roots'}
        report['root_statuses'] = {d: [r['status'] for r in state['roots'][d]] for d in DOMAINS}
        out.save_json('RESULT.json', native(report))
        out.save_json('RECEIPT.json', {'schema': SCHEMA + '.receipt', 'status': state['status'],
            'exit_code': code, 'source': O.identity(source_raw), 'input': O.identity(input_raw),
            'argv': list(sys.argv), 'environment': environment, 'counters': B.record(),
            'science_child_processes': 0, 'launcher_parent_is_a_separate_process': True,
            'external_watchdog_observation_owned_by_launcher': True,
            'self_hard_exit_seconds': 175, 'cgroup_hard_limit_claim': False,
            'normal_complete_expected_files': len(CAPS),
            'actual_files_before_manifest': len(out.sizes)+1,
            'new_NN_or_weight_acceptance': False})
        out.manifest()
        if state['status'] == 'BOUNDED_CACHED_BREAKPOINT_MENU_COMPLETE':
            O.guard(set(out.sizes) == set(CAPS), 'complete20 saved artifacts')
        print(json.dumps({'status': state['status'], 'exit_code': code,
                          'files': len(out.sizes), 'bytes': sum(out.sizes.values())}, sort_keys=True))
    return code


if __name__ == '__main__':
    raise SystemExit(main())

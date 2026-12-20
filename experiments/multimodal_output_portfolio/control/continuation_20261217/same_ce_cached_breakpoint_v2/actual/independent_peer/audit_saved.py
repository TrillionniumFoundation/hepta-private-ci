"""Independent saved-data audit. Never imports/executes candidate or exp/log/DP code."""
import hashlib
import json
import shlex
import stat
from fractions import Fraction as F
from math import gcd, lcm
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parent.parent
ROOT = HERE.parent / 'same_ce_cached_breakpoint_v2'
SCI, PARENT = ROOT / 'actual_local_one', ROOT / 'launcher_run_01'
OLD = HERE.parent / 'same_ce_dual_dp_v1' / 'actual_local_one'
DOMAINS = ('public_history', 'actor_feature')
TASKS = {1: 3, 2: 3, 3: 1, 5: 1}
D = 3377596642099200000
H, S, GRID = 1024 * D, 1 << 202, 1 << 192
CURRENT = '677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8'
FLOOR_CENTER = '95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2'
checks, watched = [], {}
parsed_fraction_peak = 0


def ck(name, condition):
    if not condition:
        raise AssertionError(name)
    checks.append({'name': name, 'passed': True})


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def identity(raw):
    return {'bytes': len(raw), 'sha256': sha(raw), 'computed_git_object': git(raw)}


def signature(p):
    s = p.lstat()
    return s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns


def read(p, cap=4 << 20):
    p = Path(p).absolute()
    ck('regular no-symlink ' + str(p),
       not any(x.is_symlink() for x in (p, *p.parents)) and stat.S_ISREG(p.lstat().st_mode))
    before = signature(p)
    ck('bounded file ' + str(p), 0 <= before[3] <= cap)
    raw = p.read_bytes()
    ck('stable read ' + str(p), before == signature(p) and len(raw) == before[3])
    watched[str(p)] = (before, sha(raw))
    return raw


def unique(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError('duplicate JSON key ' + k)
        out[k] = v
    return out


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique)


def integer(word):
    if type(word) is not str or str(int(word)) != word:
        raise ValueError('noncanonical integer word')
    return int(word)


def rat(pair):
    global parsed_fraction_peak
    if type(pair) is not list or len(pair) != 2:
        raise TypeError('rational pair required')
    a, b = map(integer, pair)
    if b <= 0 or gcd(abs(a), b) != 1:
        raise ValueError('noncanonical reduced rational')
    bits = max(abs(a).bit_length(), b.bit_length())
    if bits > 512:
        raise ValueError('saved normalized rational exceeds 512 bits')
    parsed_fraction_peak = max(parsed_fraction_peak, bits)
    return F(a, b)


def endpoint(d):
    if set(d) != {'numerator', 'denominator'}:
        raise TypeError('original CE endpoint object required')
    return rat([d['numerator'], d['denominator']])


def native(x):
    if type(x) is F:
        return [str(x.numerator), str(x.denominator)]
    if isinstance(x, dict):
        return {k: native(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [native(v) for v in x]
    return x


def display(x, digits=20):
    n = abs(x.numerator) * 10 ** digits // x.denominator
    return ('-' if x < 0 else '') + str(n // 10 ** digits) + '.' + str(n % 10 ** digits).zfill(digits)


def manifest(directory, caps, totalcap, name):
    entries = list(directory.iterdir())
    ck('exact namespace ' + str(directory), {p.name for p in entries} == set(caps))
    raw = {p.name: read(p, caps[p.name]) for p in entries}
    doc = parse(raw[name])
    pins = {r['name']: r for r in doc['files']}
    ck('manifest unique names ' + name, len(pins) == len(doc['files'])
       and set(pins) == set(raw) - {name} and doc['manifest_excludes_itself'] is True)
    for n, r in pins.items():
        ck('manifest full identity ' + str(directory) + '/' + n, r == {'name': n, **identity(raw[n])})
    ck('manifest byte sum ' + str(directory), sum(len(raw[n]) for n in pins) == doc['total_before_manifest'])
    ck('total cap ' + str(directory), sum(map(len, raw.values())) <= totalcap)
    return raw, doc


spec_raw = read(ROOT / 'INPUT.json', 16384)
spec = parse(spec_raw)
ck('final input blob', git(spec_raw) == '21464ac3129a2104e35fed9e26953054eee9aa2e')
raw, manifest_doc = manifest(SCI, spec['output_caps'], 4 << 20, 'ARTIFACT_MANIFEST.json')
parent_caps = {'launcher.original.py': 32768, 'launch.original.json': 16384,
               'STDOUT.txt': 524288, 'STDERR.txt': 524288,
               'LAUNCHER_RECEIPT.json': 65536, 'LAUNCHER_MANIFEST.json': 16384}
praw, pmanifest = manifest(PARENT, parent_caps, 2 << 20, 'LAUNCHER_MANIFEST.json')
ck('child20 parent6', len(raw) == 20 and len(praw) == 6)
ck('same supplied final INPUT bytes', raw['input.original.json'] == spec_raw)
ck('source final blob', git(raw['source.original.py']) == '5669be05d043fa7e2dd25fa329e985b760b68ace'
   and sha(raw['source.original.py']) == spec['source_sha256'])
ck('source original copied intact', raw['source.original.py'] == read(ROOT / 'cached_breakpoint.py', 49152))
ck('exact launcher blob', git(praw['launcher.original.py']) == '9e2db537e39d1b316dfd6641a58b9093ef7066de')
ck('exact RUN blob', git(praw['launch.original.json']) == '51253b5b6e0a2a05f1e1d078649b6545fba62cc4')
ck('current and floor center stay distinct', spec['current'] == CURRENT and spec['floor_center'] == FLOOR_CENTER)
ck('fixed budget/menu', (spec['max_new_DP'], spec['max_intersections_per_task'], spec['max_new_exp'],
   spec['max_new_log'], spec['quality_tasks']) == (264, 32, 0, 5, [[c, m] for c, m in TASKS.items()]))

docs = {n: parse(b) for n, b in raw.items() if n.endswith('.json')}
mapping, cache_doc = docs['mapping.original.json'], docs['exp_cache.original.json']
admission, replay = docs['ADMISSION.json'], docs['REPLAY.json']
cert_doc, result, receipt = docs['CERTIFICATES.json'], docs['RESULT.json'], docs['RECEIPT.json']
zero_doc, old_final = docs['old_zero.original.json'], docs['old_final.original.json']
baseline_interval, old_input = docs['baseline_interval.original.json'], docs['old_input.original.json']
old_result, old_receipt = docs['old_result.original.json'], docs['old_receipt.original.json']
rename = {'source.original.py': 'operator.original.py', 'interval_core.original.py': 'interval_core.original.py',
          'mapping.original.json': 'mapping.original.json', 'EXP_INTERVALS.json': 'exp_cache.original.json',
          'ZERO_CERTIFICATES.json': 'old_zero.original.json', 'FINAL_CERTIFICATES.json': 'old_final.original.json',
          'baseline_interval.original.json': 'baseline_interval.original.json', 'input.original.json': 'old_input.original.json',
          'RESULT.json': 'old_result.original.json', 'RECEIPT.json': 'old_receipt.original.json',
          'ARTIFACT_MANIFEST.json': 'old_manifest.original.json'}
old_pins = {r['name']: r for r in docs['old_manifest.original.json']['files']}
ck('eleven old members exact', set(rename) == set(spec['files']) == set(admission['consumed_originals']) and len(old_pins) == 13)
for oldname, newname in rename.items():
    p = spec['files'][oldname]
    ck('frozen old pin ' + oldname, p == {'path': oldname, 'bytes': len(raw[newname]),
        'sha256': sha(raw[newname]), 'git_blob': git(raw[newname])})
    ck('same raw old original ' + oldname, raw[newname] == read(OLD / oldname))
    ck('admission consumed identity ' + oldname, admission['consumed_originals'][oldname] == identity(raw[newname]))
    if oldname != 'ARTIFACT_MANIFEST.json':
        ck('prior manifest identity ' + oldname, old_pins[oldname] == {'name': oldname, **identity(raw[newname])})
ck('old completed evidence preserved', old_result['status'] == old_receipt['status'] == 'BOUNDED_DUAL_MENU_COMPLETE'
   and old_receipt['exit_code'] == 0 and old_result['finite_menu_complete'] and old_result['final_bounds_complete'])
ck('mapping pinned original', git(raw['mapping.original.json']) == '65a2eaf2c33de1966550cf7c0e3637001e1339d6')
ck('core unchanged', git(raw['interval_core.original.py']) == 'e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40')
ck('provenance unknown not promoted', baseline_interval['input_provenance_verified'] is False
   and baseline_interval['population_error_bound'] is None)

ck('mapping dimensions', len(mapping['variables']) == 360 and len(mapping['leaves']) == 584
   and len(mapping['equalities']) == 112 and len(mapping['greater_equal_inequalities']) == 392)
ck('global scale', rat(mapping['global_context_probability']) == F(1, 8))
ck('saved cache identity', len(cache_doc['rows']) == 408 and cache_doc['grid_bits'] == 192
   and cache_doc['core_sha256'] == sha(raw['interval_core.original.py']))
cache = {}
for i, row in enumerate(cache_doc['rows']):
    key = row['reward_q32_raw']
    lo, hi = integer(row['lower_grid_integer']), integer(row['upper_grid_integer'])
    ck('cache record ' + str(i), type(key) is int and key not in cache and 0 < lo <= hi <= GRID)
    cache[key] = F(lo, GRID), F(hi, GRID)
ck('exact cache reward keys', list(cache) == sorted({r['reward_q32_raw'] for r in mapping['leaves']}))
center = F(mapping['center_q32_raw'], 1 << 32)
ck('same objective center', mapping['center_q32_raw'] == cache_doc['center_q32_raw'] == 2662452046
   and center == endpoint(baseline_interval['center']))
lower, upper = [F()] * 360, [F()] * 360
qualities = [[F()] * 360 for _ in range(4)]
leaf_weight = [F()] * 360
denominator_lcm = 1
leaves_by_root = [[] for _ in range(8)]
for i, leaf in enumerate(mapping['leaves']):
    j, c, ch = leaf['variable'], leaf['context'], rat(leaf['chance'])
    ck('leaf identity/chance ' + str(i), leaf['index'] == i and c == j // 45 and ch in (F(1), F(1, 2)))
    lo, hi = cache[leaf['reward_q32_raw']]
    lower[j] += ch * lo
    upper[j] += ch * hi
    leaf_weight[j] += ch
    for mode, word in enumerate(leaf['quality']):
        q = rat(word)
        ck('leaf quality domain ' + str(i) + ':' + str(mode), 0 <= q <= 1)
        qualities[mode][j] += ch * q
        denominator_lcm = lcm(denominator_lcm, q.denominator)
    leaves_by_root[c].append(leaf)
ck('eight original73 leaves', [len(v) for v in leaves_by_root] == [73] * 8)
x0 = list(map(rat, mapping['baseline_occupancy']))
atoms = []
for i, leaf in enumerate(mapping['leaves']):
    n = x0[leaf['variable']] * rat(leaf['chance']) * 1024
    ck('baseline leaf integer mass ' + str(i), n > 0 and n.denominator == 1)
    atoms.append({'count': int(n), 'reward_q32_raw': leaf['reward_q32_raw'], 'continuation_f64_bits': '0000000000000000'})
strict_bytes = json.dumps({'eta_f64_bits': '3ff0000000000000', 'atoms': atoms}, sort_keys=True, separators=(',', ':')).encode()
ck('original584 strict input SHA', sum(a['count'] for a in atoms) == 8192
   and sha(strict_bytes) == baseline_interval['input_sha256'])
baseline_pl = sum((a * x for a, x in zip(lower, x0)), F()) / 8
baseline_pu = sum((a * x for a, x in zip(upper, x0)), F()) / 8
ck('original partition lower exact', baseline_pl == endpoint(baseline_interval['partition_interval']['lower']))
ck('original partition upper exact', baseline_pu == endpoint(baseline_interval['partition_interval']['upper']))
old_ce = [endpoint(baseline_interval['ce_interval'][k]) for k in ('lower', 'upper')]
ck('four original endpoints ordered', 0 < baseline_pl <= baseline_pu <= 1 and old_ce[0] <= old_ce[1])

floors = parse(old_input['embedded_originals']['run_bound'])['generator_continuation']['quality_floors']
recovery = parse(old_input['embedded_originals']['recovery_quality'])
ck('original kappa role unchanged', floors == recovery['fixed_floors']
   and old_input['current_checkpoint_sha256'] == CURRENT and old_input['floor_checkpoint_sha256'] == FLOOR_CENTER)


def row_convert(row, c):
    ck('one-root original matrix row', all(j // 45 == c for j, _, _ in row['terms']))
    return {**row, 'terms': [(j - 45 * c, rat([a, b])) for j, a, b in row['terms']], 'rhs': rat(row['rhs'])}


def dot(terms, x):
    return sum((a * x[j] for j, a in terms), F())


blocks = {}
for c in range(8):
    eq = [row_convert(r, c) for r in mapping['equalities'] if r['terms'][0][0] // 45 == c]
    ge = [row_convert(r, c) for r in mapping['greater_equal_inequalities'] if r['terms'][0][0] // 45 == c]
    ck('public root matrix shape ' + str(c), len(eq) == 14 and len(ge) == 49)
    flow_nodes, public_alias = [], []
    for row in eq:
        if row['kind'] == 'flow':
            nodes = {j // 5 for j, a in row['terms'] if a == 1}
            ck('unique flow destination', len(nodes) == 1)
            h = next(iter(nodes)); flow_nodes.append(h)
            expected = {5 * h + a: F(1) for a in range(5)}
            if h:
                expected[(h - 1) // 2] = F(-1, 2)
            ck('original exact physical flow', dict(row['terms']) == expected and row['rhs'] == (1 if h == 0 else 0))
        else:
            public_alias.append(dict(row['terms']))
    ck('all9 flow nodes ' + str(c), sorted(flow_nodes) == list(range(9)))
    ck('five text public aliases ' + str(c), public_alias == [{5 + a: F(-1), 10 + a: F(1)} for a in range(5)])
    qrows = [r for r in ge if r['kind'] == 'quality']
    ck('four original floor rows ' + str(c), sorted(r['modality'] for r in qrows) == list(range(4)))
    for j, row in enumerate(ge[:45]):
        h = j // 5
        expected = {j: F(1)}
        if h:
            expected[(h - 1) // 2] = F(-1, 32)
        ck('original minmass ' + str(c) + ':' + str(j), row['kind'] == 'minmass'
           and dict(row['terms']) == expected and row['rhs'] == (F(1, 16) if h == 0 else 0))
    kappa = [None] * 4
    for row in qrows:
        m = row['modality']; kappa[m] = row['rhs']
        expected = {j: qualities[m][45*c+j] for j in range(45) if qualities[m][45*c+j]}
        ck('quality from same complete leaf law ' + str(c) + ':' + str(m), dict(row['terms']) == expected)
        ck('original fixed floor ' + str(c) + ':' + str(m), native(row['rhs']) == floors['rows'][c]['policy_law_quality_floor'][m])
        for q in [row['rhs'], *dict(row['terms']).values()]:
            denominator_lcm = lcm(denominator_lcm, q.denominator)
    feature_eq = eq + [{'kind': 'alias', 'rhs': F(), 'terms': [(5*(1+2*a)+b, F(-1)), (5*(2+2*a)+b, F(1))]}
                       for a in (1, 2, 3) for b in range(5)]
    for dom, es in zip(DOMAINS, (eq, feature_eq)):
        blocks[dom, c] = {'E': es, 'F': ge, 'kappa': kappa}
ck('exact D/H/S derivation', denominator_lcm == D and H == 1024 * D and S == 1024 * GRID
   and [admission[k] for k in ('D', 'H', 'S')] == list(map(str, (D, H, S))))

# Compare the additional alias rows with the earlier independently derived matrix.
feature_raw = read(HERE.parent / 'feature_policy_lp_control_v1' / 'FEATURE_RAW_MATRIX.json')
ck('prior independent feature matrix pin', git(feature_raw) == '6ac5ddb9c48a6a62870afe7edf0d375ca18a0473')
feature_matrix = parse(feature_raw)
for c in range(8):
    for key, field in (('E', 'equalities'), ('F', 'greater_equal_inequalities')):
        rr = [row_convert(r, c) for r in feature_matrix[field] if r['terms'][0][0] // 45 == c]
        ck('independent feature rows ' + key + str(c), [(r['terms'], r['rhs']) for r in rr]
           == [(r['terms'], r['rhs']) for r in blocks['actor_feature', c][key]])


def primal(dom, c, x, origin, tag):
    block = blocks[dom, c]
    ck('primal45 bounded ' + tag, len(x) == 45 and all(0 <= v <= 1 for v in x))
    for i, row in enumerate(block['E']):
        ck('primal E ' + tag + ':' + str(i), dot(row['terms'], x) == row['rhs'])
    means, residuals = [None] * 4, [None] * 4
    slacks = []
    for i, row in enumerate(block['F']):
        v = dot(row['terms'], x); residual = v - row['rhs']; slacks.append(residual)
        if row['kind'] == 'minmass':
            ck('primal minmass ' + tag + ':' + str(i), residual >= 0)
        else:
            m = row['modality']; means[m], residuals[m] = v, residual
    ck('primal qualities physical ' + tag, all(0 <= q <= 1 for q in means))
    mass = sum((leaf_weight[45*c+j] * v for j, v in enumerate(x)), F())
    ck('complete conditional terminal mass1 ' + tag, mass == 1)
    for h in range(9):
        reach = F(1) if h == 0 else x[(h-1)//2]/2
        policy = [x[5*h+a]/reach for a in range(5)]
        ck('behavioral minmass policy ' + tag + ':' + str(h), reach > 0 and sum(policy) == 1 and min(policy) >= F(1, 16))
    cost = [sum((v * coeff[45*c+j] for j, v in enumerate(x)), F()) for coeff in (lower, upper)]
    ck('same-law cost bracket ' + tag, 0 < cost[0] <= cost[1] <= 1)
    out = {'origin': origin, 'occupancy': x, 'cost_interval': cost, 'quality_means': means,
           'floor_residuals': residuals, 'all_original_P0_rows_checked': True,
           'all_four_floors': all(q >= 0 for q in residuals), 'neural_realization': None}
    return out, slacks


def x_from_menus(menus, tag):
    ck('nine extreme menus ' + tag, len(menus) == 9)
    x = []
    for h, menu in enumerate(menus):
        ck('D16 extreme menu ' + tag + ':' + str(h), len(menu) == 5 and all(type(v) is int for v in menu)
           and sorted(menu) == [1, 1, 1, 1, 12])
        reach = F(1) if h == 0 else F(menus[0][(h-1)//2], 32)
        x.extend(reach * F(k, 16) for k in menu)
    return x


def dual(dom, c, ys, mus, lam, value, x, tag):
    block = blocks[dom, c]
    ck('dual dimensions ' + tag, len(ys) == len(block['E']) and len(mus) == 49 and len(lam) == 4)
    ck('dual multiplier domains ' + tag, all(q >= 0 for q in mus) and lam[0] == 0 and all(0 <= q <= 65536 for q in lam))
    cols, rhs = [F()] * 45, F()
    for rows, weights in ((block['E'], ys), (block['F'], mus)):
        for i, (row, w) in enumerate(zip(rows, weights)):
            rhs += w * row['rhs']
            for j, a in row['terms']:
                cols[j] += w * a
            if row['kind'] == 'quality':
                ck('dual quality-row binding ' + tag + ':' + str(i), w == lam[row['modality']])
    for j, v in enumerate(cols):
        ck('dual exact original column ' + tag + ':' + str(j), v == lower[45*c+j])
    ck('dual exact RHS ' + tag, rhs == value)
    p, slacks = primal(dom, c, x, 'extreme_D16_oracle', tag)
    for i, row in enumerate(block['F']):
        if row['kind'] == 'minmass':
            ck('P0 complementarity ' + tag + ':' + str(i), mus[i] * slacks[i] == 0)
    ck('modified-cost equality proves oracle optimum ' + tag,
       p['cost_interval'][0] - sum((l*r for l, r in zip(lam, p['floor_residuals'])), F()) == value)
    mins = [None] * 9
    for row, y in zip(block['E'], ys):
        if row['kind'] == 'flow':
            h = next(iter({j//5 for j, a in row['terms'] if a == 1}))
            mins[h] = y
    return p, mins


certificate_summaries = []


def full_certificate(dom, c, cert, tag):
    ck('full certificate role ' + tag, cert['domain'] == dom and cert['context'] == c
       and cert['neural_realization'] is None and cert['original_matrix_dual_checked'] is True)
    ys, mus, lam = (list(map(rat, cert[k])) for k in ('equal_y', 'greater_lambda', 'quality_lambda'))
    x = x_from_menus(cert['relaxed_D16_counts'], tag)
    value = rat(cert['value'])
    p, mins = dual(dom, c, ys, mus, lam, value, x, tag)
    for k, value2 in (('node_minima', mins), ('witness_cost_interval', p['cost_interval']),
                      ('witness_quality_means', p['quality_means']), ('witness_floor_residuals', p['floor_residuals'])):
        ck('complete derived field ' + tag + ':' + k, cert[k] == native(value2))
    ck('witness full-floor flag ' + tag, cert['witness_satisfies_this_context_four_floors'] is p['all_four_floors'])
    certificate_summaries.append({'tag': tag, 'lambda': native(lam), 'value': native(value),
        'witness_floor_residuals': native(p['floor_residuals']), 'all_floors': p['all_four_floors']})
    return {'native': cert, 'x': x, 'p': p, 'ys': ys, 'mus': mus, 'lam': lam, 'value': value}


old_cert, zero_cert, baseline = {}, {}, {}
for dom in DOMAINS:
    for c in range(8):
        tag = dom + ':' + str(c)
        zero_cert[dom, c] = full_certificate(dom, c, zero_doc['certificates'][dom][c], 'old_zero:' + tag)
        old_cert[dom, c] = full_certificate(dom, c, old_final['certificates'][dom][c], 'old_final:' + tag)
        p, _ = primal(dom, c, x0[45*c:45*c+45], 'original_677d_baseline', 'baseline:' + tag)
        baseline[dom, c] = p
        ck('current baseline feasible all original rows ' + tag, p['all_four_floors'])
        ck('saved baseline means ' + tag, native(p['quality_means']) == replay['all_baseline_quality_means'][dom][c]
           == recovery['candidate']['contexts'][c]['policy_weighted_quality'])
        ck('old evidence bounds ordered ' + tag, 0 < zero_cert[dom,c]['value'] <= old_cert[dom,c]['value'] <= p['cost_interval'][0])
        ck('old fixed single row ' + tag, all(v == 0 for i,v in enumerate(old_cert[dom,c]['lam']) if i != TASKS.get(c)))
        ck('zero multiplier ' + tag, zero_cert[dom,c]['lam'] == [F()] * 4)
ck('replay counters independently empty', replay['new_DP_calls'] == replay['new_exp_calls'] == 0
   and replay['all_original_dual_columns'] == 32 * 45)

search_raw = raw['SEARCH.jsonl'].splitlines(keepends=True)
search = [parse(line) for line in search_raw]
ck('complete JSONL lines', all(line.endswith(b'\n') for line in search_raw))
ck('fixed header', search[0] == {'fixed_order': list(DOMAINS), 'maximum_new_DP_entries': 264, 'new_exp': 0,
   'query_payload': 'complete original dual plus exact 45 extreme occupancies', 'schema': 'hepta.fixed677d.cached-breakpoint.v2.search'})
queries, pointer, next_call = [], 1, 1
query_dict_peak = query_den_peak = query_num_peak = 0


def read_query(dom, c, stage, iteration):
    global pointer, next_call, query_dict_peak, query_den_peak, query_num_peak
    event = search[pointer]
    tag = 'query:' + str(next_call)
    ck('query schedule ' + tag, (event['domain'], event['context'], event['stage'], event['iteration'], event['call_id'])
       == (dom, c, stage, iteration, next_call))
    ck('complete query cap ' + tag, len(search_raw[pointer]) <= 7168)
    pointer += 1; next_call += 1
    packed = event['complete_dual_and_extreme_occupancy']
    den = integer(packed['denominator']); nums = list(map(integer, packed['numerators']))
    ie, ig = packed['equal_indices'], packed['greater_indices']
    ck('packed exact schema ' + tag, set(packed) == {'denominator', 'numerators', 'equal_indices', 'greater_indices',
        'value', 'quality_lambda', 'occupancy_denominator', 'occupancy_numerators'})
    ck('packed denominator bound ' + tag, den > 0 and den.bit_length() <= 285)
    ck('packed dictionary bound ' + tag, 1 <= len(nums) <= 47 and len(nums) == len(set(nums))
       and all(abs(v).bit_length() <= 320 for v in nums))
    ck('packed index domain ' + tag, len(ie) == len(blocks[dom,c]['E']) and len(ig) == 49
       and all(type(i) is int and 0 <= i < len(nums) for i in ie+ig))
    ys, mus = [F(nums[i], den) for i in ie], [F(nums[i], den) for i in ig]
    ck('packed denominator minimal lossless ' + tag, lcm(*(q.denominator for q in ys+mus)) == den)
    table, indices = [], []
    for q in ys+mus:
        n = q * den
        ck('lossless packed scalar ' + tag, n.denominator == 1)
        if n.numerator not in table:
            table.append(n.numerator)
        indices.append(table.index(n.numerator))
    ck('packed first-occurrence representation ' + tag, table == nums and indices == ie+ig)
    lam = list(map(rat, packed['quality_lambda']))
    ck('only declared active modality ' + tag, lam[TASKS[c]] == rat(event['lambda'])
       and all(v == 0 for m,v in enumerate(lam) if m != TASKS[c]))
    xn = packed['occupancy_numerators']
    ck('full45 integer occupancies ' + tag, packed['occupancy_denominator'] == 512
       and len(xn) == 45 and all(type(n) is int and 0 <= n <= 512 for n in xn))
    x = [F(n, 512) for n in xn]
    menus = []
    for h in range(9):
        reach = F(1) if h == 0 else x[(h-1)//2]/2
        row = [16*x[5*h+a]/reach for a in range(5)]
        ck('packed extreme count integrality ' + tag + ':' + str(h), all(v.denominator == 1 for v in row))
        menus.append([int(v) for v in row])
    ck('packed x rederived from menus ' + tag, x == x_from_menus(menus, tag))
    value = rat(packed['value'])
    p, minima = dual(dom, c, ys, mus, lam, value, x, tag)
    A, g = p['cost_interval'][0], blocks[dom,c]['kappa'][TASKS[c]] - p['quality_means'][TASKS[c]]
    ck('A/g exact independent ' + tag, rat(event['A']) == A and rat(event['g']) == g
       and (A*S).denominator == 1 and (g*H).denominator == 1)
    ck('query line exact ' + tag, A + lam[TASKS[c]]*g == value)
    ck('query verified flags match arithmetic ' + tag, event['all_original_columns_verified'] is True
       and event['all_four_floors'] is p['all_four_floors'])
    cert = {'domain': dom, 'context': c, 'equal_y': ys, 'greater_lambda': mus, 'quality_lambda': lam,
            'node_minima': minima, 'relaxed_D16_counts': menus, 'value': value,
            'witness_cost_interval': p['cost_interval'], 'witness_quality_means': p['quality_means'],
            'witness_floor_residuals': p['floor_residuals'], 'witness_satisfies_this_context_four_floors': p['all_four_floors'],
            'original_matrix_dual_checked': True, 'neural_realization': None}
    item = {'native': native(cert), 'x': x, 'p': p, 'ys': ys, 'mus': mus, 'lam': lam, 'value': value,
            'A': A, 'g': g, 'lambda': lam[TASKS[c]], 'call_id': event['call_id'], 'event': event}
    queries.append({'call_id': item['call_id'], 'domain': dom, 'context': c, 'stage': stage, 'iteration': iteration,
                    'lambda': native(item['lambda']), 'A': native(A), 'g': native(g), 'value': native(value),
                    'floor_residuals': native(p['floor_residuals']), 'all_floors': p['all_four_floors'],
                    'dictionary_entries': len(nums), 'denominator_bits': den.bit_length()})
    query_dict_peak = max(query_dict_peak, len(nums)); query_den_peak = max(query_den_peak, den.bit_length())
    query_num_peak = max(query_num_peak, *(abs(n).bit_length() for n in nums))
    return item


def saved_line(cert, dom, c):
    p = cert['p']
    m = TASKS[c]
    return {**cert, 'A': p['cost_interval'][0], 'g': blocks[dom,c]['kappa'][m]-p['quality_means'][m],
            'lambda': cert['lam'][m], 'call_id': 'saved_zero'}


root_summary = []
for dom in DOMAINS:
    for c in range(8):
        tag = dom + ':' + str(c)
        saved = cert_doc['roots'][dom][c]
        best, feasible = old_cert[dom,c], baseline[dom,c]
        z = zero_cert[dom,c]
        queries_here = 0; last_intersection = None; closure = None; rejected_mixture = None
        history = []

        def update(item):
            global best, feasible
            ck('new dual below existing feasible ' + tag, item['value'] <= feasible['cost_interval'][0])
            before_best, before_hi = best['value'], feasible['cost_interval'][1]
            if item['value'] > best['value']:
                best = item
            if item['p']['all_four_floors'] and item['p']['cost_interval'][1] < feasible['cost_interval'][1]:
                feasible = item['p']
            history.append({'call': item['call_id'], 'strict_dual_update': item['value'] > before_best,
                            'strict_feasible_upper_update': feasible['cost_interval'][1] < before_hi})

        def close(cert, p, record):
            global best, feasible, closure, status
            ck('closure all original floors ' + tag, p['all_four_floors'])
            ck('closure full primal/dual equality ' + tag, p['cost_interval'][0] == cert['value'])
            ck('closure all quality complementarity ' + tag,
               all(l*r == 0 for l,r in zip(cert['lam'], p['floor_residuals'])))
            for i, row in enumerate(blocks[dom,c]['F']):
                ck('closure each original F complementarity ' + tag + ':' + str(i),
                   cert['mus'][i] * (dot(row['terms'], p['occupancy']) - row['rhs']) == 0)
            ck('no prior lower exceeds closure ' + tag, best['value'] <= cert['value'])
            best, feasible, closure, status = cert, p, record, 'RATIONAL_LOWER_LP_CLOSED'

        zp = {**z['p'], 'origin': 'saved_zero_extreme_D16'}
        status = 'NOT_QUERIED_VALID_OLD_BOUND'
        if zp['all_four_floors']:
            close(z, zp, {'kind': 'verified_saved_zero', 'new_DP': False})
        elif c not in TASKS:
            status = 'UNKNOWN_FIXED_ROW_UNAVAILABLE'
        else:
            left = saved_line(z, dom, c)
            ck('strict zero bracket slope ' + tag, left['g'] > 0)
            right = read_query(dom, c, 'high', 0); queries_here += 1; update(right)
            ck('fixed high lambda ' + tag, right['lambda'] == 65536 and 'bracket' not in right['event']
               and 'branch' not in right['event'])
            if right['g'] == 0:
                if right['p']['all_four_floors']:
                    close(right, right['p'], {'kind': 'high_zero_slope'})
                else:
                    status = 'UNKNOWN_OTHER_FLOOR'
            elif right['g'] > 0:
                status = 'UNKNOWN_BRACKET'
            else:
                seen = set()
                for iteration in range(1, 33):
                    ck('strict bracket slopes/order ' + tag, left['g'] > 0 > right['g'] and left['lambda'] <= right['lambda'])
                    dg = left['g'] - right['g']; db = dg*H
                    ck('exact delta_b lattice ' + tag, db.denominator == 1 and 0 < db <= 2*H)
                    db = int(db)
                    lam = (right['A'] - left['A'])/dg
                    ck('crossing in current bracket ' + tag, left['lambda'] <= lam <= right['lambda'] and 0 <= lam <= 65536)
                    if lam in seen:
                        status = 'UNKNOWN_REPEATED_POINT'; break
                    seen.add(lam)
                    common = left['A'] + lam*left['g']
                    ck('two old lines at same lambda ' + tag, common == right['A'] + lam*right['g'])
                    item = read_query(dom, c, 'intersection', iteration); queries_here += 1; update(item)
                    expected_bracket = {'left_call': left['call_id'], 'right_call': right['call_id'],
                                        'old_common_value': native(common), 'delta_b': str(db)}
                    ck('exact saved crossing ' + tag, item['lambda'] == lam and item['event']['bracket'] == expected_bracket)
                    ck('certified oracle below old lines ' + tag, item['value'] <= common)
                    branch = ('test_two_line_mixture' if item['value'] == common else 'test_zero_slope'
                              if item['g'] == 0 else 'replace_lower' if item['g'] > 0 else 'replace_upper')
                    ck('saved branch exact ' + tag, item['event']['branch'] == branch)
                    last_intersection = {'lambda': lam, 'old_common_value': common, 'new_dual_value': item['value'],
                        'left_call': left['call_id'], 'right_call': right['call_id'], 'new_call': item['call_id'], 'delta_b': str(db)}
                    if item['value'] == common:
                        theta = -right['g']/dg
                        ck('strict two-extreme mixing weight ' + tag, 0 < theta < 1)
                        x = [theta*a+(1-theta)*b for a,b in zip(left['x'], right['x'])]
                        mixed, _ = primal(dom, c, x, 'same_lambda_two_extreme_occupancy_mixture', 'mixture:' + tag)
                        ck('same mixed cost equals dual ' + tag, mixed['cost_interval'][0] == item['value'])
                        for label, values, scale in (('x', x, 1024*db), ('q', mixed['quality_means'], H*db),
                                                      ('cost', mixed['cost_interval'], S*db)):
                            ck('mixed denominator lattice ' + tag + ':' + label, all((q*scale).denominator == 1 for q in values))
                        if not mixed['all_four_floors']:
                            status, rejected_mixture = 'UNKNOWN_OTHER_FLOOR', mixed
                        else:
                            close(item, mixed, {'kind': 'same_lambda_two_line_mixture', 'theta': theta, 'lambda': lam,
                                'common_value': common, 'delta_b': str(db), 'left_A_g': [left['A'], left['g']],
                                'right_A_g': [right['A'], right['g']], 'left_occupancy': left['x'], 'right_occupancy': right['x']})
                        break
                    if item['g'] == 0:
                        if item['p']['all_four_floors']:
                            close(item, item['p'], {'kind': 'queried_zero_slope'})
                        else:
                            status = 'UNKNOWN_OTHER_FLOOR'
                        break
                    if item['g'] > 0:
                        left = item
                    else:
                        right = item
                else:
                    status = 'UNKNOWN_ITERATION_CAP'
        finish = search[pointer]
        ck('root finish order/status/counters ' + tag, finish == {'stage': 'root_complete', 'domain': dom, 'context': c,
           'status': status, 'entered': queries_here, 'verified_saved': queries_here})
        ck('root status record bound ' + tag, len(search_raw[pointer]) <= 1024)
        pointer += 1
        expected_rec = {'domain': dom, 'context': c, 'modality': TASKS.get(c), 'status': status,
                        'best_dual': best['native'], 'baseline_feasible': baseline[dom,c], 'feasible': feasible,
                        'closure': closure, 'new_queries_entered': queries_here, 'new_queries_verified_and_saved': queries_here}
        if last_intersection is not None:
            expected_rec['last_intersection'] = last_intersection
        if rejected_mixture is not None:
            expected_rec['rejected_mixture'] = rejected_mixture
        ck('entire saved root reconstructed ' + tag, saved == native(expected_rec))
        checked_final = full_certificate(dom, c, saved['best_dual'], 'final:' + tag)
        saved_p, _ = primal(dom, c, list(map(rat, saved['feasible']['occupancy'])), saved['feasible']['origin'], 'final_feasible:' + tag)
        ck('full saved feasible fields ' + tag, native(saved_p) == saved['feasible'])
        ck('feasible baseline never discarded as evidence ' + tag, saved['baseline_feasible'] == native(baseline[dom,c]))
        root_summary.append({'domain': dom, 'context': c, 'status': status, 'queries': queries_here,
            'closure_kind': closure['kind'] if closure else None, 'mix_theta': native(closure.get('theta')) if closure else None,
            'dual_value': native(checked_final['value']), 'cost_interval': native(saved_p['cost_interval']),
            'quality_means': native(saved_p['quality_means']), 'floor_residuals': native(saved_p['floor_residuals']),
            'primal_minus_dual': native(saved_p['cost_interval'][0]-checked_final['value']),
            'strict_update_history': history, 'neural_realization': None})
ck('all search records consumed once', pointer == len(search) and len(search) == 1 + 16 + len(queries))
ck('bounded complete query menu', len(queries) <= 264 and [q['call_id'] for q in queries] == list(range(1, len(queries)+1)))

aggregate_report = {}
for dom in DOMAINS:
    roots = cert_doc['roots'][dom]
    lo = sum((rat(r['best_dual']['value']) for r in roots), F()) / 8
    hi = sum((rat(r['feasible']['cost_interval'][1]) for r in roots), F()) / 8
    factors, common = [], 8*S
    for c, r in enumerate(roots):
        a, b = rat(r['best_dual']['value']), rat(r['feasible']['cost_interval'][1])
        factor = lcm(a.denominator//gcd(a.denominator, S), b.denominator//gcd(b.denominator, S))
        ck('one-root both-endpoints factor ' + dom + str(c), 1 <= factor <= 2*H and (c in TASKS or factor == 1))
        factors.append(str(factor)); common *= factor
    closed = all(r['status'] == 'RATIONAL_LOWER_LP_CLOSED' for r in roots)
    expected = {'lower': lo, 'upper': hi, 'width': hi-lo, 'root_factors': factors, 'common_denominator': str(common),
                'all_rational_lower_roots_closed': closed, 'if_all_closed_remaining_gap_is_saved_exp_width_only': closed}
    ck('global factor1/8 exactly once ' + dom, result['cost_bounds'][dom] == native(expected))
    ck('global denominator bound ' + dom, common.bit_length() <= 497 and (lo*common).denominator == (hi*common).denominator == 1
       and max(q.denominator.bit_length() for q in (lo, hi, hi-lo)) <= 497)
    ck('global partition physical domain ' + dom, F(1,8192) <= lo <= hi <= 1)
    exact_width = sum((sum(((upper[45*c+j]-lower[45*c+j])*rat(r['feasible']['occupancy'][j])
                           for j in range(45)), F()) for c,r in enumerate(roots)), F())/8
    if closed:
        ck('closed remaining width is only cached-exp width ' + dom, exact_width == hi-lo)
    ce = result['CE_bounds'][dom]
    llog, ulog = list(map(rat, ce['lower_log_interval'])), list(map(rat, ce['upper_log_interval']))
    ck('saved log enclosures ordered/grid ' + dom, llog[0] <= llog[1] <= 0 and ulog[0] <= ulog[1] <= 0
       and all((q*GRID).denominator == 1 for q in llog+ulog))
    cel, ceu = center-ulog[1], center-llog[0]
    ck('CE correct opposite-endpoint arithmetic ' + dom, rat(ce['lower']) == cel and rat(ce['upper']) == ceu and cel <= ceu)
    ck('same baseline two CE endpoints ' + dom, ce['old_actual_NN_interval'] == native(old_ce))
    ck('gain and two quantization-error direction ' + dom, rat(ce['actor_only_Q32_gain_upper']) == ceu-old_ce[0]
       and rat(ce['unquantized_gain_upper']) == ceu-old_ce[0]+F(1,1<<32))
    ck('root lower not above feasible NN/c+ ' + dom, lo <= baseline_pl <= baseline_pu and old_ce[0] <= ceu)
    ck('not NN realization ' + dom, ce['relaxed_feasible_primal_is_not_neural_realization'] is True)
    aggregate_report[dom] = {**native(expected), 'CE_lower': native(cel), 'CE_upper': native(ceu),
        'CE_width': native(ceu-cel), 'CE_lower_decimal_truncated': display(cel), 'CE_upper_decimal_truncated': display(ceu),
        'actual_NN_CE_lower': native(old_ce[0]), 'Q32_gain_upper': native(ceu-old_ce[0]),
        'Q32_gain_upper_decimal_truncated': display(ceu-old_ce[0]),
        'unquantized_gain_upper': ce['unquantized_gain_upper'], 'same_feasible_exp_width': native(exact_width),
        'log_enclosure_values_independently_recomputed': False}
ck('tightened-domain optimum ordering', rat(result['cost_bounds']['public_history']['lower'])
   <= rat(result['cost_bounds']['actor_feature']['lower']))
ck('all16 closure status independently derived', result['all_rational_lower_LPs_closed'] is
   all(r['status'] == 'RATIONAL_LOWER_LP_CLOSED' for r in root_summary))
ck('root status arrays', result['root_statuses'] == {d: [r['status'] for r in cert_doc['roots'][d]] for d in DOMAINS})
ck('scientific nonclaims', result['new_model_policy_or_weights'] is None and result['production_adopted'] is False
   and result['shared_NN_optimum_computed'] is False and result['true_exponential_optimum_is_exact_rational'] is False)

run, pr = parse(praw['launch.original.json']), parse(praw['LAUNCHER_RECEIPT.json'])
terminal_raw = read(ROOT/'root_actual_review'/'NORMAL_TERMINAL.json', 65536)
launch_raw = read(ROOT/'root_actual_review'/'LAUNCH_REQUEST.json', 65536)
terminal, launch = parse(terminal_raw), parse(launch_raw)
process_raw = read(ROOT/'PROCESS.json', 65536); process = parse(process_raw)
ck('frozen PROCESS blob', git(process_raw) == '076a357a2fe2041d06619972ebd6f497087ad009')
ck('normal launch exact original command', launch['arguments'] == process['arguments'])
argv = shlex.split(launch['arguments']['cmd'])
ck('one absolute normal launcher invocation', argv[0] == 'exec' and argv[1:6] == [spec['python'], '-I', '-S', '-B', '-u']
   and pr['actual_parent_argv'] == argv[6:] and launch['one_launch'] is True)
ck('actual child argv same fixed RUN', pr['child_argv'] == run['child_argv'] and receipt['argv'] == run['child_argv'][5:])
ck('argv source/input SHA', run['child_argv'][6] == sha(raw['source.original.py']) and run['child_argv'][8] == sha(spec_raw)
   and run['launcher_sha256'] == sha(praw['launcher.original.py']))
ck('same actual absolute directories', run['child_out'] == str(SCI) and run['parent_out'] == str(PARENT)
   and run['data_root'] == str(OLD) and launch['arguments']['workdir'] == str(WORK))
ck('normalterminal exact role/session', terminal['session_id'] == 19035 and terminal['observed_exit_code'] == terminal['terminal']['exit_code'] == 0
   and terminal['prepared_commit'] == launch['prepared_commit'] == '0e0507b38fb2d04a60d9d01c328088b4a2c35aae')
terminal_output = parse(terminal['terminal']['output'])
ck('normal terminal complete publication', terminal_output == {'child_returncode': 0, 'parent_exit_code': 0, 'parent_files': 6, 'publication_complete': True})
stdout = parse(praw['STDOUT.txt'])
ck('child stdout exact summary', stdout == {'bytes': sum(map(len,raw.values())), 'exit_code': 0, 'files': 20, 'status': result['status']})
ck('no hidden stderr', praw['STDERR.txt'] == b'')
ck('normal complete source status', result['status'] == receipt['status'] == 'BOUNDED_CACHED_BREAKPOINT_MENU_COMPLETE'
   and result['admission_complete'] and result['menu_complete'] and result['bounds_complete'] and result['active_task'] is None)
ck('child receipt/source/input', receipt['source'] == identity(raw['source.original.py']) and receipt['input'] == identity(spec_raw)
   and receipt['exit_code'] == 0 and receipt['actual_files_before_manifest'] == 19 and receipt['normal_complete_expected_files'] == 20)
ck('parent confirms exact child manifest', pr['child_artifacts'] == {'all_present_files_SHA_verified': True,
   'all_rational_lower_LPs_closed': result['all_rational_lower_LPs_closed'], 'bytes': sum(map(len,raw.values())),
   'complete20': True, 'files': 20, 'manifest': identity(raw['ARTIFACT_MANIFEST.json']), 'not_neural_adoption': True,
   'scientific_status': result['status']})
ck('parent lifecycle success', pr['child_processes_created'] == 1 and pr['child_reaped'] and pr['cleanup_reaped']
   and pr['child_returncode'] == pr['parent_exit_code'] == 0 and not pr['child_wall_timeout']
   and not pr['cleanup_deadline_reached'] and pr['logs_complete'] and pr['log_overflow'] is None
   and pr['log_EOF'] == {'STDERR.txt': True, 'STDOUT.txt': True})
ck('separate-process limits not group limits', pr['one_parent_plus_one_child'] and pr['cgroup_claim'] is False
   and pr['RSS_not_summed_or_claimed_as_group_limit'] is True and receipt['cgroup_hard_limit_claim'] is False
   and receipt['science_child_processes'] == 0 and receipt['launcher_parent_is_a_separate_process'])
ck('parent original limits', pr['parent_limits'] == {'AS':[134217728,268435456], 'CORE':[0,0], 'CPU':[20,161],
   'FSIZE':[2097152,4194304], 'NOFILE':[32,32]} and pr['child_wall_limit_seconds'] == 180 and pr['parent_self_hard_exit_seconds'] == 200)
env = receipt['environment']
ck('child original limit receipts', all(env[k] == v for k,v in {'AS':[268435456,268435456], 'CORE':[0,0],
   'CPU':[160,161], 'FSIZE':[4194304,4194304], 'NOFILE':[32,32], 'child_processes':0}.items())
   and env['executable'] == spec['python'] and env['python'].startswith('3.12.16 ')
   and len(env['affinity']) == 1 and env['nice'] >= 15)
ck('resource scope nulls retained', env['hard_cgroup_memory_or_CPU_claim'] is False and env['private_cloud_profile_admitted'] is False
   and run['resources']['combined_AS_or_RSS_limit'] is None and receipt['self_hard_exit_seconds'] == 175)
counts = result['counters']
ck('entered/saved query counters independently aligned', counts['dp_calls'] == receipt['counters']['dp_calls'] == len(queries)
   == sum(r['new_queries_entered'] for d in DOMAINS for r in cert_doc['roots'][d])
   == sum(r['new_queries_verified_and_saved'] for d in DOMAINS for r in cert_doc['roots'][d]))
ck('log entered/returned with completed bounds', counts['log_calls'] == result['log_calls_returned'] == 5
   and counts['interval_work'] == {'exp_squares':0,'exp_terms':0,'log_terms':480}
   and counts['exp_calls'] == result['new_exp_calls'] == 0)
for name in ('checks','dp_calls','exp_calls','interval_work','log_calls','peak_DP_rational_bits','work_units'):
    ck('stable final budget counter ' + name, counts[name] == receipt['counters'][name])
ck('retained budget bounds', counts['peak_DP_rational_bits'] <= 512 and counts['work_units'] <= 8000000)
ck('actual timing order/prepublication bounds', 0 <= counts['CPU_seconds'] <= receipt['counters']['CPU_seconds'] <= pr['child_reaped_CPU_seconds'] < 160
   and 0 <= counts['wall_seconds'] <= receipt['counters']['wall_seconds'] <= pr['child_elapsed_to_observed_reap_seconds'] < 180
   and pr['parent_CPU_seconds'] < 20 and pr['parent_elapsed_before_publication_seconds'] < 200)
ck('reported child RSS identity', counts['maxrss_bytes'] == receipt['counters']['maxrss_bytes'] == pr['child_reaped_maxrss_bytes'])
for path, (before, digest) in watched.items():
    p = Path(path)
    ck('original unchanged after all checks ' + path, signature(p) == before and sha(p.read_bytes()) == digest)

report = {'schema': 'hepta.control-theory.cached-breakpoint-v2-independent-saved-audit.v1',
    'passed': True, 'check_count': len(checks), 'all_science_files': {n: identity(b) for n,b in raw.items()},
    'all_parent_files': {n: identity(b) for n,b in praw.items()},
    'normal_terminal': identity(terminal_raw), 'launch_request': identity(launch_raw),
    'science_bytes': sum(map(len,raw.values())), 'parent_bytes': sum(map(len,praw.values())),
    'original_D': str(D), 'H': str(H), 'S': str(S), 'current_checkpoint': CURRENT, 'floor_center': FLOOR_CENTER,
    'search_records': len(search), 'new_query_count_independently_verified': len(queries),
    'new_query_original_columns_verified': 45*len(queries), 'old_and_final_full_certificates': len(certificate_summaries),
    'root_closures': root_summary, 'queries': queries, 'certificate_checks': certificate_summaries,
    'global_brackets': aggregate_report, 'saved_fraction_peak_bits': parsed_fraction_peak,
    'packed_query_dictionary_peak': query_dict_peak, 'packed_query_denominator_peak_bits': query_den_peak,
    'packed_query_numerator_peak_bits': query_num_peak,
    'actual_reported_counters': receipt['counters'], 'actual_parent_receipt': pr,
    'baseline_four_endpoints': {'partition': native([baseline_pl,baseline_pu]), 'CE': native(old_ce)},
    'scope': {'candidate_imported_or_executed': False, 'DP_or_projection_or_model_or_codec_called': False,
        'exp_or_log_recomputed': False, 'new_candidate_selected': False, 'new_launch_or_ref_mutation': False,
        'saved_exp_and_log_enclosures_rely_on_frozen_core_and_prior_static_proof': True,
        'original_media_quality_truth_recomputed': False, 'shared_NN_optimum_proven': False,
        'exact_rational_lower_LP_optimum_verified': result['all_rational_lower_LPs_closed'],
        'true_exponential_optimum_only_enclosed': True,
        'private_cloud_or_group_cgroup_admission_proven': False,
        'entered_DP_returned_count_note': 'All this complete run query entries have full saved records; failed-prefix DP returned count is not separately observable.',
        'source_internal_primitive_work_and_check_counters_independently_replayed': False}}
HERE.mkdir(parents=True, exist_ok=True)
for name, obj in (('REPORT.json', report), ('CHECKS.json', {'checks': checks, 'passed': len(checks), 'failed': 0})):
    with (HERE/name).open('x', encoding='utf-8') as stream:
        json.dump(obj, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write('\n')
print(json.dumps({'passed': True, 'checks': len(checks), 'queries': len(queries), 'root_closures': len(root_summary),
    'result_files': [str(HERE/'REPORT.json'),str(HERE/'CHECKS.json')]}))

"""Constrained occupancy programming on one source-bound E6 probability DAG.

No Actor, checkpoint edits, probability-law fitting, or new-world sampling.
The floating solver proposes. Exact rational flow and full PMFs decide.
"""
import os
for _key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'

import argparse
from collections import Counter, defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import io
from itertools import combinations
import json
import math
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import traceback
import zipfile

CONTRACT = json.loads(r'''{"CPU_hard":520,"CPU_soft":500,"LP_solver":"scipy.optimize.linprog highs-ds","all_eta_submitted":true,"alpha":"19/20","artifacts":["PROTOCOL.json","SUMMARY.json","RESULT.json","ETA_RESULTS.json","CANDIDATE_CHECKS.json","POLICY.private.json","SOLVER_RAW_0.private.npz","SOLVER_RAW_1.private.npz","SOLVER_RAW_2.private.npz","PRIMARY_PMF_0.private.bin","PRIMARY_PMF_1.private.bin","PRIMARY_PMF_2.private.bin","PRIMARY_PMF_3.private.bin","SECONDARY_PMF_0.private.bin","SECONDARY_PMF_1.private.bin","SECONDARY_PMF_2.private.bin","SECONDARY_PMF_3.private.bin"],"baseline_CVaR":"75660473739824333/72057594037927936","budgets":"mean >= E6 mean; CVaR <= E6 CVaR; calls <= E6 calls","candidate_CPU_stop":465,"candidate_order":"descending rigorous upper then ascending eta ordinal","control_edges":437,"control_nodes":396,"environment_policy":"Record actual Python/NumPy/SciPy/HiGHS versions before real LPs; fixed highs-ds algorithm, synthetic backend qualification, independent exact rational candidate and dual checks; no installation or version search.","eta_count":276,"exact_acceptance_uses_tolerance":false,"failure_rule":"preserve every completed eta and candidate result; no automatic resubmission or unrecorded solver changes","fallback_probability_bits":40,"gamma":"1/4","gradient_calls":0,"inclusive_call_cost":"1/100","lower_bound":"only exact rational deployed-policy PMFs passing all three original budgets","maximum_artifact_bytes":67108864,"maximum_candidate_eta_checks":32,"maximum_file_bytes":4194304,"maximum_random_degrees":3,"new_Actor_calls":0,"new_worlds":0,"objective":"mean - CVaR95(loss)/4 - inclusive_calls/100","old_support_safe_reruns":0,"original_checkpoint_updates":0,"per_LP_wall_seconds":2.0,"physical_compute_price":"unknown","policy_class":"randomized Markov on full source-bound state+fee DAG; not the original 159-weight class","population_quality_claim":false,"primary_input":{"archive":{"bytes":727420,"sha256":"fc1072463d66ab1a85eddde2353db431b0dc0f5c6756c58c92caec577cd31a94"},"files":29,"manifest":{"bytes":3387,"sha256":"f3c5d98e15e487ca3a4c2dd668b08f24d505e9142296e1fbc23dd4c551d37ff5"},"uncompressed_bytes":2227641},"probability_scalars":833,"production_adoption":false,"request_id":"wsp25-3b67-constrained-occupancy-v1","schema":"hepta-three-budget-occupancy-contract-v1","secondary_use":"only after durable selected policy freeze; no reselection; archived exposed secondary law","solver_tolerances":{"dual":1e-09,"primal":1e-09},"status":"pre-execution-source-review","support_cutoff":"1e-10","support_safe_files":{"CANDIDATE.private.json":{"bytes":4050,"sha256":"5fcbe59369b252ff62020a2575fc62aabcc155baa658d86376cafe44e049a1cf"},"PMF_archived_independent_support_safe.private.bin":{"bytes":69,"sha256":"7c8c135c84de974b2dbeb80785f08d33c49b7c28094c248478c2dd81d5d269ab"},"PMF_learned_exact_support_safe.private.bin":{"bytes":4156,"sha256":"4d2d362b6edba4bd840f8d0d858f916c1c11567e933a96cecc73e47dec9026d1"},"RESULT.json":{"bytes":17969,"sha256":"c96ba1080c4ca1b0975b5058c0b64a7bc9ecfe1ab56e57cfd441e7557144a57a"}},"sweep_CPU_stop":350,"upper_bound":"exact rational max-dual residual repair using calls<=7; unresolved eta retains inherited Q48 upper","verification_gap_target":"1/100000000","wall_seconds":540}''')
ZERO, ONE = F(0), F(1)
ALPHA, GAMMA, CALL_PRICE = F(19, 20), F(1, 4), F(1, 100)
MAX_BITS = 65536
MAX_FILE = 4 * 1024**2
COUNTS = Counter()


def require(condition, label):
    if not condition:
        raise ValueError(label)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def atomic(path, value, binary=False):
    path = Path(path)
    raw = value if binary else encoded(value)
    require(len(raw) <= MAX_FILE, 'output file bound')
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    directory = os.open(str(path.parent), os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return dict(file=path.name, **pin(raw))


def checked(q):
    require(type(q) is F, 'fraction type')
    require(max(abs(q.numerator).bit_length(), q.denominator.bit_length()) <= MAX_BITS, 'fraction bit bound')
    return q


def fraction_bytes(q):
    q = checked(q)
    a, b = abs(q.numerator), q.denominator
    x = a.to_bytes(max(1, (a.bit_length() + 7) // 8), 'big')
    y = b.to_bytes(max(1, (b.bit_length() + 7) // 8), 'big')
    return struct.pack('>BII', int(q < 0), len(x), len(y)) + x + y


def record(q):
    q = checked(q)
    scale = 1 << 64
    lo = q.numerator * scale // q.denominator
    hi = -((-q.numerator * scale) // q.denominator)
    return dict(display=float(q), Q64=[lo, hi], sha256=hashlib.sha256(fraction_bytes(q)).hexdigest())


def read_fraction(raw, offset):
    require(offset + 9 <= len(raw), 'fraction header')
    sign, n, d = struct.unpack_from('>BII', raw, offset)
    offset += 9
    require(sign in (0, 1) and 1 <= n <= 8192 and 1 <= d <= 8192, 'fraction sizes')
    require(offset + n + d <= len(raw), 'fraction bytes')
    left, right = raw[offset:offset+n], raw[offset+n:offset+n+d]
    require((n == 1 or left[0] != 0) and right[0] != 0, 'canonical integer')
    a, b = int.from_bytes(left, 'big'), int.from_bytes(right, 'big')
    require(math.gcd(a, b) == 1 and not (a == 0 and sign), 'canonical fraction')
    return checked(F(-a if sign else a, b)), offset+n+d


def read_slots(raw):
    require(len(raw) >= 20, 'slot header')
    magic, first, count, width = struct.unpack_from('<8sIII', raw)
    require(magic == b'HPTGEV1\0' and width in (1, 2), 'slot codec')
    rows, offset = [], 20
    for _ in range(count):
        row = []
        for _ in range(width):
            value, offset = read_fraction(raw, offset)
            row.append(value)
        rows.append(tuple(row))
    require(offset == len(raw), 'slot trailing bytes')
    return first, rows


def read_old_pmf(raw):
    require(len(raw) >= 16, 'old PMF header')
    magic, count, size = struct.unpack_from('<8sII', raw)
    require(magic in (b'HPTGPM1\0', b'HPTSPM1\0'), 'old PMF codec')
    require(1 <= count <= 108 and 1 <= size <= 8192 and 16+size <= len(raw), 'old PMF sizes')
    body = raw[16:16+size]
    require(body[0] != 0, 'old PMF denominator')
    denominator, offset = int.from_bytes(body, 'big'), 16+size
    result, previous, common = {}, None, denominator
    for _ in range(count):
        reward, offset = read_fraction(raw, offset)
        require(offset+5 <= len(raw), 'old PMF atom header')
        calls, size = struct.unpack_from('<BI', raw, offset)
        offset += 5
        require(1 <= calls <= 7 and 1 <= size <= 8192 and offset+size <= len(raw), 'old PMF atom size')
        body = raw[offset:offset+size]
        offset += size
        require(body[0] != 0, 'old PMF atom canonical')
        numerator = int.from_bytes(body, 'big')
        require(0 < numerator <= denominator, 'old PMF mass')
        key = (reward, calls)
        require(previous is None or previous < key, 'old PMF ordering')
        previous = key
        result[key] = F(numerator, denominator)
        common = math.gcd(common, numerator)
    require(offset == len(raw) and common == 1 and sum(result.values(), ZERO) == 1, 'old PMF complete')
    COUNTS['inherited_pmf_decodes'] += 1
    return result


def archive_read(path, expected_archive=None, expected_files=None):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'input file identity')
    raw = path.read_bytes()
    require(len(raw) <= MAX_FILE, 'input archive bound')
    if expected_archive is not None:
        require(pin(raw) == expected_archive, 'input archive pin')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) <= 64, 'unique archive members')
        require(sum(a.file_size for a in z.infolist()) <= 8*1024**2, 'input expansion bound')
        require(all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in names), 'input paths')
        if expected_files is None:
            m = z.read('MANIFEST.json')
            require(pin(m) == CONTRACT['primary_input']['manifest'], 'input manifest pin')
            expected_files = json.loads(m)['files']
            require(set(names) == set(expected_files) | {'MANIFEST.json'}, 'input manifest names')
        else:
            require(set(names) == set(expected_files), 'baseline bundle names')
        values = {}
        for name, expected in expected_files.items():
            body = z.read(name)
            require(pin(body) == {k: expected[k] for k in ('bytes', 'sha256')}, 'member pin: '+name)
            values[name] = body
    return values, pin(raw)


def primary_nodes(files):
    layout = json.loads(files['CLOSURE_LAYOUT.private.json'])
    keys = json.loads(files['AUGMENTED_KEYS.private.json'])
    program = json.loads(files['PROGRAM.private.json'])
    require(layout['all_parts_required'] is True and len(layout['parts']) == 4, 'closure parts')
    scalars = []
    for i, part in enumerate(layout['parts']):
        require(pin(files[part['file']]) == {k: part[k] for k in ('bytes', 'sha256')}, 'closure part pin')
        first, rows = read_slots(files[part['file']])
        require(first == i*209 == part['first_row'] and len(rows) == part['rows'], 'closure indices')
        require(part['width'] == 1 and len(rows) <= 209, 'closure width')
        scalars.extend(x[0] for x in rows)
    require(len(scalars) == layout['scalar_count'] == 833, 'closure scalar count')
    nodes, used = [], []
    for i, (row, original) in enumerate(zip(layout['nodes'], program['nodes'])):
        require([row['state'], row['fee']] == keys[i], 'state and fee identity')
        require(row['state'] == original['state'] and F(row['fee']) == F(original['fee']), 'program identity')
        require(row['tick'] == original['tick'] and row['reachable'] is True, 'program tick')
        positive = scalars[row['positive_index']]
        used.append(row['positive_index'])
        edges = {}
        require(set(row['edges']) == set(original['branches']), 'branch actions')
        for action, entries in row['edges'].items():
            require([r['child'] for r in entries] == [r['child'] for r in original['branches'][action]], 'branch identity')
            edges[int(action)] = tuple((scalars[e['probability_index']], e['child']) for e in entries)
            used.extend(e['probability_index'] for e in entries)
        nodes.append(dict(state=row['state'], fee=F(row['fee']), tick=row['tick'],
            positive=positive, legal=tuple(row['legal']), edges=edges))
    require(len(nodes) == len(layout['nodes']) == len(program['nodes']) == len(keys) == 396, 'node count')
    require(sorted(used) == list(range(833)), 'one use per closure scalar')
    validate_nodes(nodes)
    COUNTS['reused_primary_closure_nodes'] += 396
    COUNTS['reused_primary_closure_edges'] += 437
    return nodes


def validate_nodes(nodes):
    require(nodes[0]['state'] == 0 and nodes[0]['fee'] == 0 and nodes[0]['tick'] == 0, 'root')
    edges = 0
    for i, node in enumerate(nodes):
        require(0 <= node['positive'] <= 1 and 0 <= node['tick'] <= 6 and node['fee'] >= 0, 'node range')
        require(set(node['legal']) == {0, 4, 5} | set(node['edges']), 'legal actions')
        for action, rows in node['edges'].items():
            require(action in (1, 2, 3) and sum(p for p, _ in rows) == 1, 'stochastic row')
            for p, j in rows:
                require(0 <= p <= 1 and j > i and j < len(nodes), 'DAG edge')
                require(nodes[j]['tick'] == node['tick']+1 and nodes[j]['fee'] >= node['fee'], 'one-step fee/tick')
                edges += 1
    require(edges == 437, 'edge count')


def secondary_nodes(files, nodes):
    world = json.loads(gzip.decompress(files['world.json.gz']))
    law = world['raw_laws']['independent']
    ids = {(row['state'], row['fee']): i for i, row in enumerate(nodes)}
    answer, correction = [], ZERO
    for i, node in enumerate(nodes):
        state, fee = node['state'], node['fee']
        edges = {}
        for action in node['edges']:
            rows = law['edges'][state][action-1]
            probabilities = [F(float(x[0])) for x in rows]
            total = sum(probabilities, ZERO)
            require(total > 0 and all(p >= 0 for p in probabilities), 'secondary row')
            correction = max(correction, abs(total-1))
            edges[action] = tuple((p/total, ids[(entry[1], fee+F(float(entry[2])))]) for p, entry in zip(probabilities, rows))
            require([j for _, j in edges[action]] == [j for _, j in node['edges'][action]], 'secondary same control graph')
        answer.append(dict(node, positive=F(float(law['posterior'][state])), edges=edges))
    validate_nodes(answer)
    COUNTS['evaluation_secondary_closure_rows'] += 396
    return answer, correction


def terminal_atoms(node, action):
    fee, p = node['fee'], node['positive']
    if action == 0:
        return ((-fee, ONE),)
    require(action in (4, 5), 'terminal action')
    win = 1-p if action == 4 else p
    return tuple((reward, probability) for reward, probability in ((1-fee, win), (-1-fee, 1-win)) if probability)


def columns(nodes):
    return [(i, a) for i, row in enumerate(nodes) for a in sorted(row['legal'])]


def coefficients(nodes, cols, eta):
    reward, hinge = [], []
    for i, a in cols:
        atoms = terminal_atoms(nodes[i], a) if a in (0, 4, 5) else ()
        reward.append(sum((r*p for r, p in atoms), ZERO))
        hinge.append(sum((max(-r-eta, ZERO)*p for r, p in atoms), ZERO))
    return reward, hinge


def metrics(pmf):
    require(pmf and sum(pmf.values(), ZERO) == 1 and all(p > 0 for p in pmf.values()), 'unit PMF')
    mean = checked(sum((r*p for (r, _), p in pmf.items()), ZERO))
    calls = checked(sum((n*p for (_, n), p in pmf.items()), ZERO))
    rest, total = 1-ALPHA, ZERO
    for (reward, _), probability in sorted(pmf.items()):
        take = min(rest, probability)
        total -= take*reward
        rest -= take
        if not rest:
            break
    require(rest == 0, 'complete tail')
    cvar = checked(total/(1-ALPHA))
    return dict(mean=mean, calls=calls, CVaR=cvar, J=checked(mean-GAMMA*cvar-CALL_PRICE*calls))


def metric_record(value):
    return {name: record(q) for name, q in value.items()}


def gate(value, parent):
    checks = dict(mean_not_lower=value['mean'] >= parent['mean'],
        CVaR_not_higher=value['CVaR'] <= parent['CVaR'], calls_not_higher=value['calls'] <= parent['calls'])
    return dict(**checks, all_three=all(checks.values()), J_strictly_higher=value['J'] > parent['J'],
        deltas={name: record(value[name]-parent[name]) for name in parent})


def deterministic_policy(record_):
    raw = bytes.fromhex(record_['hex'])
    require(pin(raw) == {k: record_[k] for k in ('bytes', 'sha256')} and len(raw) == 396, 'policy pin')
    return tuple(((a, ONE),) for a in raw)


def policy_identity(policy):
    require(len(policy) == 396, 'full policy domain')
    body = bytearray(b'HPT-LP-POLICY-V1\0')
    for row in policy:
        require(tuple(sorted(row)) == row and sum(p for _, p in row) == 1, 'canonical policy')
        body.extend(struct.pack('<B', len(row)))
        for a, p in row:
            require(0 <= a <= 5 and p > 0, 'policy probability')
            body.extend(struct.pack('<B', a))
            body.extend(fraction_bytes(p))
    return pin(bytes(body))


def actual_pmf(nodes, policy, cols):
    """Execute exported rational action probabilities, independent of LP flows."""
    require(len(policy) == len(nodes), 'policy length')
    incoming = [ZERO for _ in nodes]
    incoming[0] = ONE
    occupancy = {}
    pmf = defaultdict(F)
    calls = ZERO
    for i, (node, row) in enumerate(zip(nodes, policy)):
        require(sum(p for _, p in row) == 1 and all(p > 0 and a in node['legal'] for a, p in row), 'deployed probability row')
        calls = checked(calls+incoming[i])
        for a, pi in row:
            mass = checked(incoming[i]*pi)
            occupancy[i, a] = mass
            if not mass:
                continue
            if a in (0, 4, 5):
                for reward, p in terminal_atoms(node, a):
                    key = (reward, node['tick']+1)
                    pmf[key] = checked(pmf[key]+mass*p)
            else:
                for p, child in node['edges'][a]:
                    incoming[child] = checked(incoming[child]+mass*p)
                    COUNTS['new_policy_forward_edge_products'] += 1
    pmf = {k: p for k, p in pmf.items() if p}
    require(sum(pmf.values(), ZERO) == 1 and len(pmf) <= 1188, 'complete actual PMF')
    require(sum((F(n)*p for (_, n), p in pmf.items()), ZERO) == calls <= 7, 'calls are tick plus one')
    COUNTS['new_actual_root_pmf_evaluations'] += 1
    return pmf, [occupancy.get(col, ZERO) for col in cols]


def build_float_lp(nodes, cols, np, sparse):
    row, column, data = [], [], []
    for j, (i, a) in enumerate(cols):
        row.append(i); column.append(j); data.append(1.)
        for p, child in nodes[i]['edges'].get(a, ()):
            row.append(child); column.append(j); data.append(-float(p))
    matrix = sparse.csc_matrix((data, (row, column)), shape=(len(nodes), len(cols)))
    rhs = np.zeros(len(nodes)); rhs[0] = 1.
    return matrix, rhs


def qualify_backend(np, sparse, linprog):
    """Version-independent interface qualification before real LP dispatch."""
    # A max problem with a known optimum, one equality and three named budgets.
    objective = np.asarray([0., 2.])
    equality = sparse.csc_matrix([[1., 1.]])
    upper = np.asarray([[0., -1.], [0., 1.], [1., 1.]])
    rhs = np.asarray([-.2, .4, 1.])
    answer = linprog(-objective, A_ub=upper, b_ub=rhs, A_eq=equality, b_eq=np.asarray([1.]),
        bounds=(0, None), method='highs-ds', options=dict(presolve=True, disp=True,
        primal_feasibility_tolerance=1e-9, dual_feasibility_tolerance=1e-9))
    require(answer.status == 0 and answer.success, 'backend synthetic optimum')
    y = [F(float(x)) for x in -answer.eqlin.marginals]
    z = [max(F(float(x)), ZERO) for x in -answer.ineqlin.marginals]
    require(len(y) == 1 and len(z) == 3 and math.isfinite(float(answer.fun)), 'backend marginal interface')
    r = [ZERO, F(2)]
    columns_ = ([ZERO, ZERO, ONE], [F(-1), ONE, ONE])
    deficit = max([ZERO]+[r[j]-y[0]-sum((z[k]*columns_[j][k] for k in range(3)), ZERO) for j in range(2)])
    bound = y[0]-F(1,5)*z[0]+F(2,5)*z[1]+z[2]+deficit
    require(bound >= F(4,5) and bound-F(4,5) <= F(1,10**8), 'backend exact corrected dual optimum')
    require(abs(float(answer.x[1])-.4) <= 1e-8, 'backend primal proposal')
    versions = []
    for name, module in list(sys.modules.items()):
        if 'highs' in name.lower() and module is not None:
            constants = [getattr(module, 'HIGHS_VERSION_'+suffix, None) for suffix in ('MAJOR','MINOR','PATCH')]
            if all(isinstance(x, int) for x in constants):
                versions.append(dict(module=name, version='.'.join(map(str,constants))))
    COUNTS['synthetic_backend_LP_dispatches'] += 1
    return dict(completed=True, known_exact_optimum='4/5', exact_upper=record(bound),
        highs_versions=versions, version_banner='HiGHS native version printed in retained stdout',
        real_input_used=False)


def rigorous_dual_upper(nodes, cols, reward, hinge, eta, parent, y_float, z_float):
    """Convert proposed max-dual to exact rationals; repair via calls <= n0."""
    require(all(math.isfinite(float(v)) for v in list(y_float)+list(z_float)), 'finite proposed dual')
    y = [F(float(v)) for v in y_float]
    z = [max(F(float(v)), ZERO) for v in z_float]
    deficit, positive_columns = ZERO, 0
    for (i, a), r, h in zip(cols, reward, hinge):
        flow = y[i]-sum((p*y[child] for p, child in nodes[i]['edges'].get(a, ())), ZERO)
        objective = r-5*h-CALL_PRICE
        row_dual = flow-z[0]*r+20*z[1]*h+z[2]
        violation = objective-row_dual
        if violation > 0:
            positive_columns += 1
            deficit = max(deficit, violation)
    corrected_calls = z[2]+deficit
    upper = checked(y[0]-parent['mean']*z[0]+(parent['CVaR']-eta)*z[1]
        +parent['calls']*corrected_calls-eta/4)
    COUNTS['exact_dual_column_checks'] += len(cols)
    return upper, dict(max_positive_column_residual=record(deficit), corrected_calls_multiplier=record(corrected_calls),
        positive_columns=positive_columns, clipped_inequality_multipliers=sum(F(float(v)) < 0 for v in z_float))


def solve_small(matrix, rhs):
    n = len(rhs)
    if n == 0:
        return []
    a = [list(row)+[value] for row, value in zip(matrix, rhs)]
    for col in range(n):
        pivot = next((i for i in range(col, n) if a[i][col]), None)
        if pivot is None:
            return None
        a[col], a[pivot] = a[pivot], a[col]
        q = a[col][col]
        a[col] = [x/q for x in a[col]]
        for i in range(n):
            if i != col and a[i][col]:
                q = a[i][col]
                a[i] = [x-q*y for x, y in zip(a[i], a[col])]
    return [checked(row[-1]) for row in a]


def dot(left, right):
    return checked(sum((a*b for a, b in zip(left, right)), ZERO))


def exact_basis_candidates(nodes, cols, x_float, reward, hinge, eta, parent):
    """Eliminate DAG flows, then solve <=3 exact active budget equations."""
    index = {pair: j for j, pair in enumerate(cols)}
    default, extras = [], []
    cutoff = float(CONTRACT['support_cutoff'])
    for i, node in enumerate(nodes):
        active = [a for a in sorted(node['legal']) if float(x_float[index[i, a]]) > cutoff]
        if active:
            chosen = max(active, key=lambda a: (float(x_float[index[i, a]]), -a))
        else:
            chosen = 0
        default.append(chosen)
        extras.extend((i, a) for a in active if a != chosen)
    k = len(extras)
    if k > CONTRACT['maximum_random_degrees']:
        return [], dict(reason='positive support has more than three free action flows', degrees=k)
    extra = {pair: j for j, pair in enumerate(extras)}
    incoming = [[ZERO]*(k+1) for _ in nodes]
    incoming[0][0] = ONE
    affine = [[ZERO]*(k+1) for _ in cols]
    for i, node in enumerate(nodes):
        first = incoming[i].copy()
        for a in node['legal']:
            if (i, a) in extra:
                first[extra[i, a]+1] -= 1
        affine[index[i, default[i]]] = first
        for a in node['legal']:
            if (i, a) in extra:
                row = [ZERO]*(k+1); row[extra[i, a]+1] = ONE
                affine[index[i, a]] = row
            row = affine[index[i, a]]
            for p, child in node['edges'].get(a, ()):
                incoming[child] = [checked(v+p*w) for v, w in zip(incoming[child], row)]
    moments = []
    for weight in ([-r for r in reward], [20*h for h in hinge], [ONE]*len(cols)):
        moments.append([checked(sum((w*row[j] for w, row in zip(weight, affine)), ZERO)) for j in range(k+1)])
    bounds = [-parent['mean'], parent['CVaR']-eta, parent['calls']]
    candidates = []
    for active in combinations(range(3), k):
        z = solve_small([moments[i][1:] for i in active], [bounds[i]-moments[i][0] for i in active])
        if z is None:
            continue
        vector = [ONE]+z
        x = [dot(row, vector) for row in affine]
        if any(v < 0 for v in x):
            continue
        if any(dot(row, vector) > rhs for row, rhs in zip(moments, bounds)):
            continue
        policy = []
        for i, node in enumerate(nodes):
            total = sum((x[index[i, a]] for a in node['legal']), ZERO)
            policy.append(tuple((a, x[index[i, a]]/total) for a in sorted(node['legal']) if x[index[i, a]] > 0) if total else ((0, ONE),))
        candidates.append(dict(policy=tuple(policy), exact_occupancy=x,
            kind='exact_active_budget_reconstruction', active_budget_rows=list(active), degrees=k))
    COUNTS['exact_active_budget_small_systems'] += math.comb(3, k)
    return candidates, dict(degrees=k, feasible_active_budget_bases=len(candidates))


def quantized_candidate(nodes, cols, x_float):
    index = {pair: j for j, pair in enumerate(cols)}
    scale = 1 << CONTRACT['fallback_probability_bits']
    policy = []
    for i, node in enumerate(nodes):
        values = {a: max(F(float(x_float[index[i, a]])), ZERO) for a in node['legal']}
        total = sum(values.values(), ZERO)
        if not total:
            policy.append(((0, ONE),))
            continue
        pivot = max(values, key=lambda a: (values[a], -a))
        words = {a: (values[a]*scale/total).numerator // (values[a]*scale/total).denominator for a in values if a != pivot}
        words[pivot] = scale-sum(words.values())
        require(all(v >= 0 for v in words.values()), 'Q40 policy row')
        policy.append(tuple((a, F(words[a], scale)) for a in sorted(words) if words[a]))
    return dict(policy=tuple(policy), kind='fixed_Q40_probability_rounding', exact_occupancy=None, degrees=None)


def write_pmf(prefix, pmf, output):
    rows = sorted(pmf.items())
    require(len(rows) <= 1188, 'PMF atom maximum')
    denominator = 1
    for _, p in rows:
        denominator = math.lcm(denominator, p.denominator)
        require(denominator.bit_length() <= MAX_BITS, 'joint PMF denominator bound')
    den = denominator.to_bytes(max(1, (denominator.bit_length()+7)//8), 'big')
    parts = []
    for part in range(4):
        first = part*300
        subset = rows[first:first+300]
        raw = bytearray(struct.pack('<8sIIII', b'HPTLPM1\0', first, len(rows), len(subset), len(den))+den)
        for (reward, calls), p in subset:
            integer = p.numerator*(denominator//p.denominator)
            word = integer.to_bytes(max(1, (integer.bit_length()+7)//8), 'big')
            raw.extend(fraction_bytes(reward))
            raw.extend(struct.pack('<BI', calls, len(word)))
            raw.extend(word)
        require(len(raw) <= 2500000, 'PMF output part bound')
        parts.append(atomic(output/(prefix+str(part)+'.private.bin'), bytes(raw), True))
    return dict(atoms=len(rows), denominator_bits=denominator.bit_length(), parts=parts)


def save_policy(output, policy, source, eta, contract_pin):
    body = dict(schema='hepta-constrained-occupancy-policy-v1', completed=True, source=source,
        eta=None if eta is None else str(eta), contract=contract_pin, identity=policy_identity(policy),
        policy_class='stationary randomized Markov on exact full state plus cumulative fee',
        weights_modified=False, parameter159_realizability_claim=False,
        secondary_probability_used_for_selection=False,
        rows=[[[a, str(p)] for a, p in row] for row in policy])
    return atomic(output/'POLICY.private.json', body)


def interrupt(signum, frame):
    raise TimeoutError('frozen constrained LP resource limit')


def run(input_archive, baseline_archive, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    require(not any((output/name).exists() for name in CONTRACT['artifacts']), 'fresh output directory; preserve earlier attempts')
    started_cpu, started_wall = time.process_time(), time.monotonic()
    counts = COUNTS
    result = dict(schema='hepta-constrained-occupancy-result-v1', completed=False,
        protocol=pin(encoded(CONTRACT)), phases=[], new_worlds=0, new_Actor_calls=0,
        new_probability_closure_builds=0, checkpoint_updates=0, gradient_calls=0,
        parameter159_realizability_claim=False, population_quality_claim=False,
        production_adoption=False, physical_compute_price='unknown',
        complete_LP_sweep=False, strict_global_optimality_claim=False)
    records, solutions, candidate_records = [], {}, []
    global_upper = None
    for name in CONTRACT['artifacts']:
        atomic(output/name, b'' if name.endswith(('.bin', '.npz')) else dict(completed=False, not_started=True), binary=name.endswith(('.bin', '.npz')))
    atomic(output/'PROTOCOL.json', CONTRACT)

    def phase(name):
        result['phase'] = name
        result['phases'].append(dict(name=name, CPU_seconds=time.process_time()-started_cpu))
        result['counts'] = dict(counts)
        atomic(output/'SUMMARY.json', result)

    try:
        require(not sys.flags.optimize, 'normal Python validation mode')
        sys.set_int_max_str_digits(100000)
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        resource.setrlimit(resource.RLIMIT_CPU, (CONTRACT['CPU_soft'], CONTRACT['CPU_hard']))
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE, MAX_FILE))
        signal.signal(signal.SIGXCPU, interrupt)
        signal.signal(signal.SIGALRM, interrupt)
        signal.alarm(CONTRACT['wall_seconds'])
        phase('bind_inputs')
        files, input_identity = archive_read(input_archive, CONTRACT['primary_input']['archive'])
        baselines, baseline_identity = archive_read(baseline_archive, expected_files=CONTRACT['support_safe_files'])
        result['input_identity'] = input_identity
        result['baseline_identity'] = baseline_identity
        # Hashing raw secondary bytes above is permitted; numerical decoding is below the freeze barrier.
        nodes = primary_nodes(files)
        family = json.loads(files['POLICIES.private.json'])
        require(family['completed'] and family['all_eta_complete_before_selection'], 'completed inherited eta family')
        old_policy = dict(e6=deterministic_policy(family['inherited_policies']['e6']),
            global_eta=deterministic_policy(family['selected_policy']))
        support_record = json.loads(baselines['CANDIDATE.private.json'])
        require(support_record['completed'] is True, 'complete support-safe reference')
        old_policy['support_safe'] = deterministic_policy(support_record['policies']['support_safe'])
        old_primary = dict(e6=read_old_pmf(files['PMF_learned_exact_e6.private.bin']),
            global_eta=read_old_pmf(files['PMF_learned_exact_global.private.bin']),
            support_safe=read_old_pmf(baselines['PMF_learned_exact_support_safe.private.bin']))
        old_metrics = {name: metrics(pmf) for name, pmf in old_primary.items()}
        parent = old_metrics['e6']
        require(parent['calls'] == 7 and parent['CVaR'] == F(CONTRACT['baseline_CVaR']), 'frozen E6 budgets')
        cols = columns(nodes)
        etas = sorted({node['fee']+offset for node in nodes for offset in (-1, 0, 1)})
        require(len(etas) == 276 and len(family['eta_policies']) == 276, 'full terminal-loss eta set')
        for i, (eta, row) in enumerate(zip(etas, family['eta_policies'])):
            require(F(row['eta']) == eta and row['ordinal'] == i, 'eta order identity')
        result['primary_baselines'] = {name: dict(metrics=metric_record(value), gate_vs_e6=gate(value, parent), inherited_PMF=True)
            for name, value in old_metrics.items()}
        best_label = 'e6'
        if gate(old_metrics['support_safe'], parent)['all_three'] and old_metrics['support_safe']['J'] > parent['J']:
            best_label = 'support_safe'
        best = dict(policy=old_policy[best_label], metrics=old_metrics[best_label], pmf=old_primary[best_label],
            source='inherited_'+best_label, eta=None, new_candidate=False)
        phase('solver_environment')
        import numpy as np
        import scipy
        from scipy import sparse
        from scipy.optimize import linprog
        result['environment'] = dict(python=sys.version, numpy=np.__version__, scipy=scipy.__version__,
            affinity=sorted(os.sched_getaffinity(0)), installation_performed=False,
            version_policy='predeclared observed environment; fixed algorithm and exact validation',
            backend_qualification=qualify_backend(np, sparse, linprog))
        eq, eq_rhs = build_float_lp(nodes, cols, np, sparse)
        require(len(cols) <= 2376, 'maximum action-flow coordinates')
        raw_x = np.full((276, len(cols)), np.nan)
        raw_y = np.full((276, 396), np.nan)
        raw_z = np.full((276, 3), np.nan)
        raw_status = np.full(276, -99, dtype=np.int32)

        def save_raw_block(part):
            lower, upper = 92*part, 92*(part+1)
            buffer = io.BytesIO()
            np.savez_compressed(buffer, first=np.asarray(lower), x=raw_x[lower:upper],
                max_dual_equalities=raw_y[lower:upper], max_dual_inequalities=raw_z[lower:upper], status=raw_status[lower:upper])
            atomic(output/('SOLVER_RAW_'+str(part)+'.private.npz'), buffer.getvalue(), True)

        phase('all_276_original_budget_LPs')
        for ordinal, eta in enumerate(etas):
            require(time.process_time()-started_cpu < CONTRACT['sweep_CPU_stop'], 'reserve for exact policy verification')
            reward, hinge = coefficients(nodes, cols, eta)
            r, h = np.asarray(list(map(float, reward))), np.asarray(list(map(float, hinge)))
            objective = r-5*h-float(CALL_PRICE)
            ub = np.vstack((-r, 20*h, np.ones(len(cols))))
            ub_rhs = np.asarray([-float(parent['mean']), float(parent['CVaR']-eta), float(parent['calls'])])
            prior_upper = F(family['eta_policies'][ordinal]['score']['Q48'][1], 1 << 48)
            row = dict(ordinal=ordinal, eta=str(eta), inherited_unconstrained_upper=record(prior_upper),
                exact_infeasible_reason='eta exceeds CVaR budget' if eta > parent['CVaR'] else None)
            # Even trivially excluded eta values are submitted, so the declared 276 LP count is literal.
            before = time.process_time()
            answer = linprog(-objective, A_ub=ub, b_ub=ub_rhs, A_eq=eq, b_eq=eq_rhs,
                bounds=(0, None), method='highs-ds', options=dict(presolve=True,
                primal_feasibility_tolerance=1e-9, dual_feasibility_tolerance=1e-9,
                time_limit=CONTRACT['per_LP_wall_seconds']))
            counts['LP_dispatches'] += 1
            raw_status[ordinal] = int(answer.status)
            row.update(status=int(answer.status), message=str(answer.message), iterations=int(answer.nit),
                CPU_seconds=time.process_time()-before, solver_success=bool(answer.success))
            upper = prior_upper
            if answer.status == 0 and answer.x is not None:
                require(np.all(np.isfinite(answer.x)), 'finite solver proposal')
                raw_x[ordinal] = answer.x
                raw_y[ordinal] = -answer.eqlin.marginals
                raw_z[ordinal] = -answer.ineqlin.marginals
                upper_exact, repair = rigorous_dual_upper(nodes, cols, reward, hinge, eta, parent,
                    raw_y[ordinal], raw_z[ordinal])
                upper = min(prior_upper, upper_exact)
                row.update(floating_objective=float(-answer.fun-float(eta/4)), dual_repair=repair,
                    rigorous_repaired_dual_upper=record(upper_exact), rigorous_upper=record(upper))
                solutions[ordinal] = dict(x=answer.x.copy(), upper=upper)
            else:
                row['rigorous_upper'] = record(upper)
                row['numerical_infeasible_is_not_a_proof'] = answer.status == 2 and eta <= parent['CVaR']
            if eta <= parent['CVaR']:
                global_upper = upper if global_upper is None else max(global_upper, upper)
            row['excluded_from_global_upper_by_exact_eta_bound'] = eta > parent['CVaR']
            records.append(row)
            if (ordinal+1) % 12 == 0 or (ordinal+1) % 92 == 0 or ordinal == 275:
                save_raw_block(ordinal//92)
                atomic(output/'ETA_RESULTS.json', dict(completed_eta_count=len(records), rows=records))
                result['completed_eta_count'] = len(records)
                result['counts'] = dict(counts)
                atomic(output/'SUMMARY.json', result)
        require(len(records) == counts['LP_dispatches'] == 276, 'complete literal LP sweep')
        result['complete_LP_sweep'] = True
        for part in range(3):
            save_raw_block(part)
        phase('exact_candidate_reconstruction_and_actual_PMFS')
        order = sorted((i for i in solutions if etas[i] <= parent['CVaR']), key=lambda i: (-solutions[i]['upper'], i))
        previous_identities = set()
        for ordinal in order[:CONTRACT['maximum_candidate_eta_checks']]:
            require(time.process_time()-started_cpu < CONTRACT['candidate_CPU_stop'], 'reserve for secondary evaluation')
            if solutions[ordinal]['upper'] <= best['metrics']['J'] + F(CONTRACT['verification_gap_target']):
                break
            eta = etas[ordinal]
            reward, hinge = coefficients(nodes, cols, eta)
            candidates, summary = exact_basis_candidates(nodes, cols, solutions[ordinal]['x'], reward, hinge, eta, parent)
            candidates.append(quantized_candidate(nodes, cols, solutions[ordinal]['x']))
            eta_report = dict(ordinal=ordinal, eta=str(eta), basis=summary, candidates=[])
            for candidate in candidates:
                identity = policy_identity(candidate['policy'])
                if identity['sha256'] in previous_identities:
                    eta_report['candidates'].append(dict(kind=candidate['kind'], identity=identity, duplicate_primary_candidate=True))
                    continue
                previous_identities.add(identity['sha256'])
                matched = next((name for name, policy in old_policy.items() if policy == candidate['policy']), None)
                if matched is not None:
                    pmf = old_primary[matched]
                    occupancy = None
                    counts['complete_known_policy_pmf_reuses'] += 1
                else:
                    pmf, occupancy = actual_pmf(nodes, candidate['policy'], cols)
                value = metrics(pmf)
                if candidate['exact_occupancy'] is not None and occupancy is not None:
                    require(occupancy == candidate['exact_occupancy'], 'actual rational policy reproduces exact occupancy')
                    counts['exact_occupancy_actual_policy_equalities'] += 1
                true_hinge = sum((max(-r-eta, ZERO)*p for (r, _), p in pmf.items()), ZERO)
                supporting_cvar = eta+20*true_hinge
                require(value['CVaR'] <= supporting_cvar, 'CVaR variational direction')
                assessment = gate(value, parent)
                entry = dict(kind=candidate['kind'], identity=identity, degrees=candidate.get('degrees'),
                    active_budget_rows=candidate.get('active_budget_rows'), metrics=metric_record(value),
                    gate_vs_e6=assessment, fixed_eta_CVaR_upper=record(supporting_cvar),
                    inherited_policy_PMF_reuse=matched)
                eta_report['candidates'].append(entry)
                if assessment['all_three'] and value['J'] > best['metrics']['J']:
                    best = dict(policy=candidate['policy'], metrics=value, pmf=pmf,
                        source='LP_eta_'+str(ordinal)+'_'+candidate['kind'], eta=eta, new_candidate=True)
                counts['exact_candidate_assessments'] += 1
            candidate_records.append(eta_report)
            counts['candidate_eta_checks'] += 1
            atomic(output/'CANDIDATE_CHECKS.json', dict(rows=candidate_records))
        require(global_upper is not None and global_upper >= best['metrics']['J'], 'rigorous global upper covers certified feasible lower')
        result['optimization_bounds'] = dict(feasible_lower=record(best['metrics']['J']), upper=record(global_upper),
            gap=record(global_upper-best['metrics']['J']), exact_equality=global_upper == best['metrics']['J'],
            upper_scope='all source-bound 276 eta occupancy polytopes; inherited upper used for unresolved solver outcomes',
            unresolved_numerical_statuses=sum(r['status'] != 0 and not r['excluded_from_global_upper_by_exact_eta_bound'] for r in records))
        result['strict_global_optimality_claim'] = global_upper == best['metrics']['J']
        phase('freeze_complete_selected_policy_before_secondary')
        selected = save_policy(output, best['policy'], best['source'], best['eta'], result['protocol'])
        require(pin((output/selected['file']).read_bytes()) == {k: selected[k] for k in ('bytes', 'sha256')}, 'saved selected policy')
        result['selected_policy'] = selected
        result['selected_source'] = best['source']
        result['selected_is_new_LP_policy'] = best['new_candidate']
        result['primary_metrics'] = metric_record(best['metrics'])
        result['primary_gate_vs_e6'] = gate(best['metrics'], parent)
        result['primary_gate_vs_support_safe'] = gate(best['metrics'], old_metrics['support_safe'])
        result['selected_randomized_nodes'] = sum(len(row) > 1 for row in best['policy'])
        result['primary_PMF'] = write_pmf('PRIMARY_PMF_', best['pmf'], output)
        phase('evaluate_archived_secondary_after_freeze')
        require(pin((output/selected['file']).read_bytes()) == {k: selected[k] for k in ('bytes', 'sha256')}, 'secondary freeze barrier')
        other, correction = secondary_nodes(files, nodes)
        old_secondary = dict(e6=read_old_pmf(files['PMF_archived_independent_e6.private.bin']),
            global_eta=read_old_pmf(files['PMF_archived_independent_global.private.bin']),
            support_safe=read_old_pmf(baselines['PMF_archived_independent_support_safe.private.bin']))
        matched = next((name for name, policy in old_policy.items() if policy == best['policy']), None)
        if matched is None:
            secondary_pmf, _ = actual_pmf(other, best['policy'], cols)
        else:
            secondary_pmf = old_secondary[matched]
            counts['complete_known_policy_pmf_reuses'] += 1
        secondary_value = metrics(secondary_pmf)
        secondary_baseline_metrics = {name: metrics(pmf) for name, pmf in old_secondary.items()}
        result['secondary_baselines'] = {name: metric_record(value) for name, value in secondary_baseline_metrics.items()}
        result['secondary_metrics'] = metric_record(secondary_value)
        result['secondary_gate_vs_e6'] = gate(secondary_value, secondary_baseline_metrics['e6'])
        result['secondary_gate_vs_support_safe'] = gate(secondary_value, secondary_baseline_metrics['support_safe'])
        result['secondary_row_normalization_correction'] = record(correction)
        result['secondary_PMF'] = write_pmf('SECONDARY_PMF_', secondary_pmf, output)
        result['secondary_policy_reselection'] = False
        result['secondary_is_new_holdout'] = False
        result.update(completed=True, phase='completed', candidate_eta_limit=CONTRACT['maximum_candidate_eta_checks'],
            all_three_budgets_exactly_checked=True, original_E6_weights_unchanged_by_construction=True)
    except BaseException as error:
        result.update(completed=False, error=repr(error), traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        result.update(counts=dict(counts), CPU_seconds=time.process_time()-started_cpu,
            wall_seconds=time.monotonic()-started_wall, max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        if 'save_raw_block' in locals():
            for part in range(3):
                save_raw_block(part)
        atomic(output/'ETA_RESULTS.json', dict(completed_eta_count=len(records), rows=records))
        atomic(output/'CANDIDATE_CHECKS.json', dict(rows=candidate_records))
        atomic(output/'RESULT.json', result)
        atomic(output/'SUMMARY.json', result)
        print(json.dumps(dict(completed=result['completed'], counts=dict(counts), CPU_seconds=result['CPU_seconds'],
            new_LP_policy=result.get('selected_is_new_LP_policy'), error=result.get('error')), sort_keys=True), flush=True)
    return 0 if result['completed'] else 1


def cli():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input-archive', default='../inputs/SUPPORT_INPUT.private.zip')
    parser.add_argument('--baseline-archive', default='../inputs/SUPPORT_BASELINES.private.zip')
    parser.add_argument('--output', default='.')
    args = parser.parse_args()
    return run(args.input_archive, args.baseline_archive, args.output)


if __name__ == '__main__':
    sys.exit(cli())

"""Exact full256 head-response interpolation on frozen exposed caches only.

No forward, training, numerical solver, machine-parameter emission or deployment.
The affine intercept is saved rounded NOOP base logits, not exact W h + bias.
"""
from fractions import Fraction as F
from pathlib import Path, PurePosixPath
import argparse, hashlib, io, json, math, os, resource, signal, stat
import struct, sys, time, traceback, zipfile

COUNTS = dict(exact_rank_eliminations=0, exact_Gram_factorizations=0,
              exact_Gram_RHS=0, exact_anchor_checks=0, real_anchor_witnesses=0,
              encoder=0, head=0, decoder=0, backward=0, LP=0,
              machine_parameter_writes=0, new_labels=0, RNE32_reconstruction=0)
WRITTEN = 0
ARMS = ('raw_only', 'ideal_v2_only', 'raw_and_ideal_v2')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read(path, expected, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, 'bounded regular input')
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    need(all(getattr(before, k) == getattr(after, k)
             for k in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')), 'stable input')
    need(pin(raw) == expected, 'frozen identity: ' + str(path))
    return raw


def fq(obj):
    return F(int(obj['numerator']), int(obj['denominator']))


def serial(obj):
    if type(obj) is F:
        return dict(numerator=str(obj.numerator), denominator=str(obj.denominator))
    if isinstance(obj, dict):
        return {k: serial(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [serial(v) for v in obj]
    return obj


def save(output, name, value):
    global WRITTEN
    raw = (json.dumps(serial(value), ensure_ascii=False, sort_keys=True,
                      indent=2, allow_nan=False) + '\n').encode()
    need(len(raw) <= 32 * 2**20 and WRITTEN + len(raw) <= 64 * 2**20, 'artifact size limits')
    with (output / name).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    WRITTEN += len(raw)
    return pin(raw)


def dot(x, y):
    need(len(x) == len(y), 'dot shape')
    return sum((a * b for a, b in zip(x, y)), F())


def f32(raw):
    need(len(raw) % 4 == 0, 'F32 word extent')
    values = struct.unpack('<' + str(len(raw) // 4) + 'f', raw)
    need(all(math.isfinite(x) for x in values), 'finite frozen F32 words')
    return [F.from_float(x) for x in values]


def sqrt_interval(q, bits=80):
    """Outward rational interval; no libm error contract is assumed."""
    need(q >= 0, 'nonnegative squared quantity')
    scale = 1 << bits
    k = math.isqrt(q.numerator * scale * scale // q.denominator)
    lo = F(k, scale)
    hi = lo if lo * lo == q else F(k + 1, scale)
    need(lo * lo <= q <= hi * hi, 'independent square-root enclosure')
    return dict(lower=lo, upper=hi)


def gram_solve(basis, right_hand_sides):
    """One positive-definite integer Bareiss elimination, three scaled RHS."""
    r = len(basis)
    need(r > 0 and len(right_hand_sides) == 3, 'fixed three RHS')
    need(all(len(v) == r for v in right_hand_sides), 'Gram RHS extents')
    gram = [[sum(x * y for x, y in zip(a, b)) for b in basis] for a in basis]
    scales = [math.lcm(*(x.denominator for x in rhs)) for rhs in right_hand_sides]
    integer_rhs = [[int(x * scale) for x in rhs] for rhs, scale in zip(right_hand_sides, scales)]
    need(all(F(n, scale) == x for rhs, ints, scale in zip(right_hand_sides, integer_rhs, scales)
             for x, n in zip(rhs, ints)), 'exact rational RHS integerization')
    matrix = [gram[i][:] + [column[i] for column in integer_rhs] for i in range(r)]
    COUNTS['exact_Gram_factorizations'] += 1
    previous = 1
    for k in range(r - 1):
        pivot = matrix[k][k]
        need(pivot > 0, 'positive Gram leading principal minor; no fallback')
        for i in range(k + 1, r):
            factor = matrix[i][k]
            for j in range(k + 1, r + 3):
                numerator = pivot * matrix[i][j] - factor * matrix[k][j]
                need(numerator % previous == 0, 'exact Bareiss division')
                matrix[i][j] = numerator // previous
            matrix[i][k] = 0
        previous = pivot
    need(matrix[-1][r - 1] > 0, 'positive Gram determinant; no fallback')
    coefficients = []
    for column in range(3):
        x = [F()] * r
        for i in range(r - 1, -1, -1):
            x[i] = (F(matrix[i][r + column]) - sum((matrix[i][j] * x[j]
                     for j in range(i + 1, r)), F())) / matrix[i][i]
        x = [value / scales[column] for value in x]
        need(all(dot(gram[i], x) == right_hand_sides[column][i] for i in range(r)),
             'independent exact Gram residual')
        coefficients.append(x)
        COUNTS['exact_Gram_RHS'] += 1
    return coefficients, dict(gram=gram, determinant=str(matrix[-1][r - 1]),
                              rhs_scales=scales, integer_rhs=integer_rhs,
                              all_Gram_residuals_zero=True)


def goal(gaps, targets, lo, hi, temperature):
    act = list(zip(gaps[32:], targets[32:]))
    return dict(raw_correct=sum(g >= 0 if t == 0 else g < 0 for g, t in act),
                ideal_v2_inner_correct=sum(g >= hi if t == 0 else g < lo for g, t in act),
                inclusive_ideal_coverage=sum(-10 * temperature <= g <= 10 * temperature for g, _ in act),
                actual_softmax_or_OOD_executed=False)


def input_data(protocol, here):
    raw = read(protocol['paths']['NOOP_archive'], protocol['NOOP_archive'], 2**20)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        need(len(names) == len(set(names)) == 20, 'original twenty-member archive')
        manifest = json.loads(archive.read('SOURCE_MANIFEST.json'))
        need(len(manifest['files']) == 19 and set(names) == set(manifest['files']) | {'SOURCE_MANIFEST.json'},
             'complete original archive membership')
        members = {}
        for name, expected in manifest['files'].items():
            path = PurePosixPath(name)
            need(not path.is_absolute() and '..' not in path.parts, 'relative archive member')
            need(archive.getinfo(name).file_size <= 2**20, 'bounded original member')
            data = archive.read(name)
            need(pin(data) == expected, 'archive member: ' + name)
            members[name] = data
    need(pin(members['results/RESULT.json']) == protocol['NOOP_result'], 'prior NOOP result')
    noop = json.loads(members['results/RESULT.json'])
    need(noop['status'] == 'passed' and noop['all_72_noop_word_equal'] and noop['parameter_words_unchanged'],
         'qualified original NOOP')
    need(noop['counts']['head_returned'] == 72 and noop['counts']['full_encoder_calls'] == 0, 'prior operation scope')
    arrays = {name: members['results/' + name] for name in noop['artifacts']}
    need(all(pin(arrays[name]) == expected for name, expected in noop['artifacts'].items()), 'all frozen arrays')
    certificate = json.loads(read(protocol['paths']['geometry_certificate'], protocol['geometry_certificate'], 8 * 2**20))
    need(certificate['schema'] == 'hepta.act64-exact-geometry-certificate.v1', 'inherited geometry schema')
    need(certificate['source_inputs'] == protocol['NOOP_archive'] and certificate['noop_result'] == protocol['NOOP_result'],
         'same inherited source world')
    need([certificate['ranks'][k]['rank'] for k in ('PRICE32', 'ACT40', 'ALL72')] == [32, 35, 36],
         'frozen prefix rank proof, not a new prefix calculation')
    return noop, arrays, certificate


def evaluate(protocol, here, output, result):
    sys.path.insert(0, str(here / 'reference'))
    import geometry_reference as geometry
    noop, arrays, inherited = input_data(protocol, here)
    hidden = f32(arrays['ACT256.private.f32le'])
    base = f32(arrays['BASE_LOGITS.private.f32le'])
    a = f32(arrays['CHILD_A.private.f32le'])
    b = f32(arrays['CHILD_B.private.f32le'])
    need(len(hidden) == 72 * 256 and len(base) == 144 and len(a) == 64 and len(b) == 2,
         'original full256 input extents')
    need(b[0] == -b[1] and b[0] != 0, 'fixed nonzero antisymmetric B')
    features = [hidden[256*i:256*(i+1)] for i in range(72)]
    base_gaps = [base[2*i] - base[2*i+1] for i in range(72)]
    old_v = [(b[0] - b[1]) * value for value in a] + [F()] * 192
    observations = noop['v2_observations']
    need([row['index'] for row in observations] == list(range(72)), 'frozen row identities')
    need(all('target' not in row for row in observations[:32]), 'PRICE has no ACT labels')
    targets = [None] * 32 + [row['target'] for row in observations[32:]]
    need(targets[32:].count(0) == targets[32:].count(1) == 20, 'same exposed forty targets')
    temperature = fq(inherited['temperature'])
    need(temperature == F(protocol['temperature_numerator'], protocol['temperature_denominator']), 'fixed T')
    threshold_low = fq(inherited['ideal_threshold_interval'][0])
    threshold_high = fq(inherited['literal_threshold_interval'][1])
    need(0 < threshold_low < threshold_high < 10 * temperature, 'frozen enclosing threshold order')
    old_gaps = [c + dot(h, old_v) for c, h in zip(base_gaps, features)]
    for case in inherited['cases']:
        need([row['index'] for row in case['rows']] == list(range(72)), 'inherited row axis')
        need(all(fq(row['base_gap']) == c and fq(row['ideal_child_gap']) == g
                 and row['target'] == t for row, c, g, t in zip(case['rows'], base_gaps, old_gaps, targets)),
             'full input prefix agrees with inherited ideal gap and saved base intercept')
    columns_zero = [j for j in range(256) if all(h[j] == 0 for h in features)]
    columns_constant = [j for j in range(256) if all(h[j] == features[0][j] for h in features)]
    rank = geometry.exact_rank(features)
    COUNTS['exact_rank_eliminations'] += 1
    r = rank['rank']
    need(36 <= r <= 72, 'full-feature rank extends proven prefix')
    additional_act_rank = None
    if r < 72:
        additional_act_rank = geometry.exact_rank(features[32:])
        COUNTS['exact_rank_eliminations'] += 1
    primitive_rows = [geometry.primitive(row) for row in features]
    selected = rank['independent_rows']
    basis = [primitive_rows[i][0] for i in selected]
    anchors, deltas, right_hand_sides = [], [], []
    for name in ARMS:
        anchor = old_gaps[:]
        for i in range(32, 72):
            if targets[i] == 1 and name in ('raw_only', 'raw_and_ideal_v2'):
                anchor[i] = F(-1)
            if targets[i] == 0 and name in ('ideal_v2_only', 'raw_and_ideal_v2'):
                anchor[i] = threshold_high + 1
        required = goal(anchor, targets, threshold_low, threshold_high, temperature)
        need(required['inclusive_ideal_coverage'] == 40, 'predeclared anchor coverage; no retuning')
        need(name == 'ideal_v2_only' or required['raw_correct'] == 40, 'raw anchor target semantics')
        need(name == 'raw_only' or required['ideal_v2_inner_correct'] == 40, 'v2 anchor target semantics')
        rhs = [x - y for x, y in zip(anchor, old_gaps)]
        anchors.append(anchor)
        deltas.append(rhs)
        right_hand_sides.append([rhs[i] / primitive_rows[i][1] for i in selected])
    structure = dict(schema='hepta-act-full256-structure.v1', inherited_prefix_ranks=[32, 35, 36],
        NOOP_archive=protocol['NOOP_archive'], geometry_certificate=protocol['geometry_certificate'],
        K_rank=rank, ACT40_rank=additional_act_rank, PRICE32_rank=32,
        PRICE_null_dimension=224, protected_ACT_response_dimension=r-32,
        original_F32_array=pin(arrays['ACT256.private.f32le']), primitive_K=[row for row, _ in primitive_rows],
        row_scales=[scale for _, scale in primitive_rows], targets=targets, saved_rounded_base_gaps=base_gaps,
        inherited_ideal_child_gaps=old_gaps, old_v=old_v, fixed_B=b,
        cache_only_zero_columns=columns_zero, cache_only_constant_columns=columns_constant,
        frozen_threshold_low=threshold_low, frozen_threshold_high=threshold_high,
        temperature=temperature, anchor_names=ARMS, exact_anchor_targets=anchors, target_deltas=deltas,
        scope='real cached head response with saved rounded base-logit intercept; no encoder or machine arithmetic claim')
    result['structure'] = save(output, 'STRUCTURE.private.json', structure)
    coefficients, gram = gram_solve(basis, right_hand_sides)
    references = []
    for case in inherited['cases']:
        ref = case['reference']
        center = [fq(x) for x in ref['real_affine_center_v']]
        need(len(center) == 64, 'original prefix center extent')
        center += [F()] * 192
        norm2 = fq(ref['reference_squared'])
        residue = fq(ref['off_rank_one_residue_squared'])
        radius2 = fq(ref['exact_layer_radius_squared'])
        need(norm2 > 0 and residue >= 0 and radius2 == fq(inherited['limit'])**2 * norm2, 'inherited norm identity')
        references.append(dict(name=ref['name'], center_v=center, reference_squared=norm2,
                               perpendicular_residue_squared=residue, old_ideal_layer_radius_squared=radius2,
                               tail_reference_displacement_zero='inherited pinned original geometry source: merged reconstruction changes columns0..63 only'))
    witnesses, summaries = [], []
    for name, alpha, rhs, anchor in zip(ARMS, coefficients, deltas, anchors):
        delta_v = [sum((coefficient * row[j] for coefficient, row in zip(alpha, basis)), F()) for j in range(256)]
        responses = [dot(h, delta_v) for h in features]
        residuals = [value - required for value, required in zip(responses, rhs)]
        consistent = not any(residuals)
        need(all(residuals[i] == 0 for i in selected), 'all selected-row equations verified')
        new_v = [x + y for x, y in zip(old_v, delta_v)]
        gaps = [old + response for old, response in zip(old_gaps, responses)]
        norm2 = dot(delta_v, delta_v)
        need(norm2 == dot(alpha, [rhs[i] / primitive_rows[i][1] for i in selected]), 'minimum-norm row-span identity')
        checks = goal(gaps, targets, threshold_low, threshold_high, temperature)
        if consistent:
            need(all(g == a for g, a in zip(gaps, anchor)), 'all72 exact anchor equalities')
            need(all(response == 0 for response in responses[:32]), 'PRICE32 ideal preservation')
            need(name == 'ideal_v2_only' or checks['raw_correct'] == 40, 'real raw classification witness')
            need(name == 'raw_only' or checks['ideal_v2_inner_correct'] == 40, 'real ideal-v2 classification witness')
            COUNTS['real_anchor_witnesses'] += 1
        budget = []
        for ref in references:
            distance2 = dot([x-y for x, y in zip(new_v, ref['center_v'])],
                            [x-y for x, y in zip(new_v, ref['center_v'])]) / 2 + ref['perpendicular_residue_squared']
            budget.append(dict(reference=ref['name'], ideal_weight_distance_squared=distance2,
                ideal_relative_distance_squared=distance2/ref['reference_squared'],
                ideal_relative_distance=sqrt_interval(distance2/ref['reference_squared']),
                old_ideal_layer_radius_squared=ref['old_ideal_layer_radius_squared'],
                within_old_ideal_layer_ball=distance2 <= ref['old_ideal_layer_radius_squared'],
                original_F64_gate_evaluated=False, new_F32_merged_gate_evaluated=False,
                full_global_gate_evaluated=False))
        witness = dict(name=name, status='proved_exact_anchor_feasible' if consistent else 'proved_exact_anchor_inconsistent',
            basis_coefficients=alpha, delta_v=delta_v, new_v=new_v, all72_residuals=residuals,
            inconsistent_rows=[i for i, value in enumerate(residuals) if value],
            realized_ideal_gaps=gaps, goal_checks=checks, delta_v_norm_squared=norm2,
            ideal_head_increment_Frobenius_squared=norm2/2, ideal_head_increment_Frobenius=sqrt_interval(norm2/2),
            budgets=budget, minimum_norm_scope='this fixed equality anchor if consistent, not classification feasibility or global minimum classification budget',
            machine_parameter_candidate=False)
        witnesses.append(witness)
        summaries.append({k: witness[k] for k in ('name','status','inconsistent_rows','goal_checks',
                          'ideal_head_increment_Frobenius','budgets')})
        COUNTS['exact_anchor_checks'] += 1
    need(not any(name == 'numpy' or name.startswith('torch') or name.startswith('scipy') for name in sys.modules),
         'stdlib-only exact calculation')
    result['witnesses'] = save(output, 'ANCHORS.private.json', dict(schema='hepta-act-full256-anchor-certificate.v1',
        structure=result['structure'], references=references, gram=gram, anchors=witnesses))
    result.update(full256_rank=r, PRICE_rank=32, protected_ACT_response_dimension=r-32,
        all40_arbitrary_ideal_responses_possible=(r == 72), optional_ACT_rank=None if additional_act_rank is None else additional_act_rank['rank'],
        cache_only_zero_columns=columns_zero, cache_only_constant_columns=columns_constant, anchors=summaries,
        fixed_rounded_base_intercept=True, no_new_encoder_features=True, new_adapter_A_coordinates=192,
        inherited_old_budget_and_center_scope=True, existing_d_le_64_machine_bound_not_extended=True,
        original_vs_padded256_NOOP_not_tested=True, original_F64_gate_calls=0, actual_softmax_calls=0,
        no_new_holdout_or_quality_claim=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    sys.dont_write_bytecode = True
    if hasattr(sys, 'set_int_max_str_digits'):
        sys.set_int_max_str_digits(100000)
    os.umask(0o077)
    need(sys.flags.isolated and sys.flags.no_site, 'isolated standard-library-only interpreter')
    raw = args.protocol.read_bytes()
    need(len(raw) <= 65536, 'bounded protocol')
    protocol = json.loads(raw)
    need(protocol['schema'] == 'hepta-act-full256-protocol-v1', 'protocol schema')
    for name, expected in protocol['source_files'].items():
        rel = PurePosixPath(name)
        need(not rel.is_absolute() and '..' not in rel.parts, 'relative source path')
        read(here/name, expected, 262144)
    args.output.mkdir(parents=False, exist_ok=False)
    started, cpu = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (120, 121))
    resource.setrlimit(resource.RLIMIT_AS, (512*2**20, 512*2**20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32*2**20, 32*2**20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    allowed = sorted(os.sched_getaffinity(0))
    need(allowed, 'available CPU')
    os.sched_setaffinity(0, {allowed[0]})
    def expire(*_):
        raise TimeoutError('fixed full256 exact wall limit')
    signal.signal(signal.SIGALRM, expire)
    signal.alarm(150)
    def no_external_execution(event, arguments):
        if event.startswith('socket.') or event in ('subprocess.Popen','os.system','os.fork','os.forkpty','os.exec','os.posix_spawn'):
            raise RuntimeError('no external execution or network in scientific source')
    sys.addaudithook(no_external_execution)
    result = dict(schema='hepta-act-full256-result-v1', status='running', protocol=pin(raw),
        source=protocol['source_files']['SOURCE.py'], operation_key=protocol['operation_key'],
        environment=dict(python=sys.version, executable=sys.executable, CPU_affinity=sorted(os.sched_getaffinity(0))),
        resources=dict(CPU_soft_seconds=120, CPU_hard_seconds=121, address_space_bytes=512*2**20, alarm_seconds=150))
    code = 0
    try:
        evaluate(protocol, here, args.output, result)
        result['status'] = 'completed_exact_anchor_analysis'
    except BaseException as exc:
        code = 1
        result.update(status='failed_preserved', error_type=type(exc).__name__, error=str(exc), traceback=traceback.format_exc())
    result['counts'] = dict(COUNTS)
    result['resource_observation'] = dict(wall_seconds_before_result_write=time.monotonic()-started,
        CPU_seconds_before_result_write=time.process_time()-cpu, max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    result_pin = save(args.output, 'RESULT.json', result)
    signal.alarm(0)
    print(json.dumps(dict(status=result['status'], result=result_pin,
        wall_seconds_total=time.monotonic()-started, CPU_seconds_total=time.process_time()-cpu), sort_keys=True), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())

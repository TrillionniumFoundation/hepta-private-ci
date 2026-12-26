"""Exact readback of original peer statistics; no row generation or solver run."""

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

ROOT = Path('/workspace/scratch/27970ba03330')
FROZEN = ROOT / 'hepta-private-ci/research/pft_boundary_solver_20261214/peer_native_compile'
OUT = Path(__file__).resolve().parent
Q = 1 << 24
M = 8*Q


def raw_digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


def digest(value):
    return raw_digest(canonical(value))


def matrix(value):
    return [[F(x) for x in row] for row in value]


def mm(a, b):
    return [[sum((a[i][k]*b[k][j] for k in range(len(b))), F(0))
             for j in range(len(b[0]))] for i in range(len(a))]


def trans(a):
    return list(map(list, zip(*a)))


def inverse(a):
    n = len(a)
    work = [list(row)+[F(i == j) for j in range(n)] for i, row in enumerate(a)]
    for j in range(n):
        found = next(i for i in range(j, n) if work[i][j])
        work[j], work[found] = work[found], work[j]
        pivot = work[j][j]
        work[j] = [x/pivot for x in work[j]]
        for i in range(n):
            if i != j:
                multiplier = work[i][j]
                work[i] = [x-multiplier*y for x, y in zip(work[i], work[j])]
    return [row[n:] for row in work]


def margins(a):
    return [a[i][i]-sum((abs(a[i][j]) for j in range(len(a)) if i != j), F(0))
            for i in range(len(a))]


def word_matrix(a):
    scaled = [[x*Q*Q for x in row] for row in a]
    if any(x.denominator != 1 for row in scaled for x in row):
        raise ValueError('declared Q48 scale is not exact')
    return [[x.numerator for x in row] for row in scaled]


def gate(g, b, n):
    width = len(g)
    limits = [M]*(width-1)+[Q]
    row_margins = margins(g)
    return {
        'symmetry': g == trans(g),
        'diagonal_dominance': min(row_margins) >= 0,
        'strict_diagonal_dominance': min(row_margins) > 0,
        'gram_coordinate_caps': all(abs(g[i][j]) <= n*limits[i]*limits[j] for i in range(width) for j in range(width)),
        'rhs_coordinate_caps': all(abs(b[i][a]) <= n*limits[i]*M for i in range(width) for a in range(len(b[0]))),
        'constant_bias_second_moment': g[-1][-1] == n*Q*Q,
        'bias_first_moments_integral': all(g[i][-1] % Q == 0 for i in range(width)) and all(x % Q == 0 for x in b[-1]),
    }


def main():
    manifest_path = FROZEN / 'INPUT_MANIFEST.json'
    manifest = json.loads(manifest_path.read_bytes())
    loaded, source_checks = {}, {}
    for name, item in manifest['files'].items():
        original = Path(item['source_path']).read_bytes()
        copy = (FROZEN / 'inputs' / name).read_bytes()
        ok = original == copy and len(original) == item['bytes'] and raw_digest(original) == item['sha256']
        source_checks[name] = ok
        if not ok:
            raise ValueError('original source byte mismatch: '+name)
        loaded[name] = json.loads(original)
    common, oracle = loaded['common.json'], loaded['actual_oracle.json']
    candidate = oracle['candidate']
    checks = {
        'all_original_and_frozen_source_bytes': all(source_checks.values()),
        'oracle_flags': oracle['passed'] and oracle['actual_packets_used'] and all(oracle['checks'].values()),
        'oracle_common_candidate_binding': oracle['common_sha256'] == digest(common) == candidate['common_sha256'] and oracle['candidate_sha256'] == digest(candidate),
        'source_generation_binding': oracle['source_sha256'] == common['source_sha256'] and candidate['generation'] == common['generation'],
        'actual_replica_matches': loaded['colab_result.json']['replica']['candidate_sha256'] == digest(candidate) and loaded['colab_result.json']['replica']['candidate'] == candidate,
    }
    records, gs, bs, ids_all = {}, [], [], []
    for role in ['rog', 'colab']:
        packet = loaded[role+'_packet.json']
        body = packet['body']
        configured = common['roles'][role]
        ids = body['sample_ids']
        n = len(ids)
        checks[role+'_packet_binding'] = digest(packet) == oracle['packet_sha256'][role] and digest(body) == packet['body_sha256'] and body['common_sha256'] == digest(common) and body['source_sha256'] == common['source_sha256'] and body['local_from_canonical'] == configured['local_from_canonical'] and body['config_sha256'] == digest(loaded[role+'_config.json']) == configured['config_sha256'] and body['epoch'] == common['epoch'] and body['generation'] == common['generation'] and body['role'] == role
        checks[role+'_declared_allocation_and_count'] = n == configured['count'] == 384 and ids == [digest({'epoch': common['epoch'], 'index': configured['offset']+i}) for i in range(n)] and len(set(ids)) == n
        local_g, local_b = matrix(body['gram']), matrix(body['rhs'])
        transform = matrix(body['local_from_canonical'])
        inv = inverse(transform)
        checks[role+'_exact_inverse'] = mm(inv, transform) == [[F(i == j) for j in range(9)] for i in range(9)]
        g, b = mm(mm(inv, local_g), trans(inv)), mm(inv, local_b)
        gq, bq = word_matrix(g), word_matrix(b)
        gates = gate(gq, bq, n)
        checks[role+'_canonical_numeric_gate'] = all(gates.values())
        records[role] = {'n': n, 'packet_sha256': digest(packet), 'local_margins': list(map(str, margins(local_g))), 'local_is_sdd': min(margins(local_g)) >= 0, 'canonical_margins': list(map(str, margins(g))), 'canonical_margins_q48': [str(x) for x in margins(gq)], 'minimum_canonical_margin_q48': str(min(margins(gq))), 'numeric_gate': gates, 'canonical_gram_q48': [[str(x) for x in row] for row in gq], 'canonical_rhs_q48_feature_major': [[str(x) for x in row] for row in bq]}
        gs.append(gq); bs.append(bq); ids_all.extend(ids)
    gsum = [[sum(g[i][j] for g in gs) for j in range(9)] for i in range(9)]
    bsum = [[sum(b[i][a] for b in bs) for a in range(3)] for i in range(9)]
    request = json.loads((FROZEN / 'fixture/native_input.json').read_bytes())
    checks['canonical_sum_equals_actual_oracle'] = gsum == word_matrix(matrix(candidate['canonical_gram'])) and bsum == word_matrix(matrix(candidate['canonical_rhs']))
    checks['canonical_sum_equals_native_fixture'] = [str(x) for row in gsum for x in row] == request['expected_statistics']['gram_q48_decimal'] and [str(x) for row in trans(bsum) for x in row] == request['expected_statistics']['rhs_q48_decimal']
    checks['merged_count_and_id_disjointness'] = len(ids_all) == len(set(ids_all)) == candidate['n'] == request['expected_statistics']['sample_count'] == 768 and digest(sorted(ids_all)) == candidate['sample_ids_sha256']
    merged_gates = gate(gsum, bsum, len(ids_all))
    checks['merged_numeric_gate'] = all(merged_gates.values())
    checks['margin_sum_inequality'] = all(margins(gsum)[i] >= sum(margins(g)[i] for g in gs) for i in range(9))
    checks['merged_known_minimum'] = min(margins(gsum)) == 62505037015810048

    caps = {'moment_abs': 2**70, 'bias_cross_abs': 2**67, 'bias_diagonal': 2**64,
            'off_diagonal_sum': 64*2**70, 'd_strict_upper': 2**72,
            'accepted_sdd_row_l1_upper': 2**71, 'hessian_diag_strict_upper': 2**73,
            'residual_abs_strict_upper': 2**101, 'residual_numerator_strict_upper': 2**108,
            'all_action_delta_squared_strict_upper': 2**67}
    checks['caps_fit_declared_integer_types'] = all(value < 2**127 for key, value in caps.items())
    checks['residual_bound_arithmetic'] = 2*2**70*2**27 + 2*2**72*2**27 + 2**24*2**70 < 2**101 and 65*2**101 < 2**108
    checks['delta_bound_arithmetic'] = 16*65*(2*2**27)**2 < 2**67
    examples = {
        'realizable_rank_one_not_sdd': {'gram_normalized': [[1,1,1],[1,1,1],[1,1,1]], 'margins': [-1,-1,-1], 'rank': 1, 'n': 1, 'row': [1,1,1]},
        'affine_sdd_not_invariant': {'canonical_gram': [[2,0],[0,2]], 'local_from_canonical': [[1,2],[0,1]], 'local_gram': [[10,4],[4,2]], 'local_margins': [6,-2]},
        'sdd_does_not_imply_integer_rows': {'n':2, 'gram_q48': [['1','0'],['0',str(2*Q*Q)]], 'rhs_q48': [['0'],['0']], 'reason': 'sum x_i=0 forces x2=-x1; sum x_i^2=2*x1^2 cannot equal 1 for integer Q24 words'},
        'sdd_does_not_imply_rhs_range': {'n':2, 'gram_q48': [['0','0'],['0',str(2*Q*Q)]], 'rhs_q48': [['1'],['0']], 'reason': 'zero feature diagonal forces every real feature to zero, so nonzero feature RHS is impossible'},
    }
    checks['fixed_affine_counterexample'] = mm(mm([[F(1),F(2)],[F(0),F(1)]], [[F(2),F(0)],[F(0),F(2)]]), [[F(1),F(0)],[F(2),F(1)]]) == [[F(10),F(4)],[F(4),F(2)]]
    checks['fixed_rank_one_non_sdd'] = margins([[F(1)]*3 for _ in range(3)]) == [-1,-1,-1]
    checks['fixed_nonrealizable_examples_pass_numeric_gate'] = all(gate([[1,0],[0,2*Q*Q]], [[0],[0]], 2).values()) and all(value for key, value in gate([[0,0],[0,2*Q*Q]], [[1],[0]], 2).items() if key != 'strict_diagonal_dominance')
    report = {'schema': 'hepta.stats-import.exact-readback.v1', 'passed': all(checks.values()), 'checks': checks, 'source_manifest_sha256': raw_digest(manifest_path.read_bytes()), 'source_files': manifest['files'], 'roles': records, 'merged': {'n':len(ids_all), 'margins_q48':list(map(str,margins(gsum))), 'margins_normalized':list(map(str,margins([[F(x,Q*Q) for x in row] for row in gsum]))), 'numeric_gate':merged_gates}, 'caps':{key:str(value) for key,value in caps.items()}, 'fixed_examples':examples, 'source_sha256':raw_digest(Path(__file__).read_bytes()), 'protocol_sha256':raw_digest((OUT/'PROTOCOL.zh-CN.md').read_bytes()), 'row_generation':False, 'solver_run':False, 'scope':'Original peer statistics transformed exactly into the declared canonical basis; numerical gate only; no semantic-source authentication or owner permission inferred.'}
    path = OUT / 'SHARD_READBACK.first.json'
    with path.open('x') as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
        handle.write('\n')
    print(json.dumps({'passed':report['passed'], 'checks':len(checks), 'failed':[k for k,v in checks.items() if not v], 'roles':{role:{'local_margins':rec['local_margins'],'canonical_margins':rec['canonical_margins'],'minimum_canonical_margin_q48':rec['minimum_canonical_margin_q48']} for role,rec in records.items()},'merged':report['merged'],'path':str(path)}, ensure_ascii=False, indent=2))
    if not report['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()

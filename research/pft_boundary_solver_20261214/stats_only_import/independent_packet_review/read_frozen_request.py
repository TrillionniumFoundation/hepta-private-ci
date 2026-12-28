"""Independent readback of frozen artifacts; no generator/native/solver is run."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path

ROOT = Path('/workspace/scratch/27970ba03330')
REPO = ROOT / 'hepta-private-ci'
TASK = REPO / 'research/pft_boundary_solver_20261214/stats_only_import'
OUT = Path(__file__).resolve().parent / 'FROZEN_INPUT_REVIEW.json'
Q = 1 << 24


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def read(path):
    return json.loads(path.read_bytes())


def mm(left, right):
    return [[sum((x * right[k][j] for k, x in enumerate(row)), Fraction(0))
             for j in range(len(right[0]))] for row in left]


def trans(value):
    return [list(row) for row in zip(*value)]


def differences(left, right, prefix=()):
    if type(left) is not type(right):
        return [prefix]
    if isinstance(left, dict):
        if left.keys() != right.keys():
            return [prefix]
        return [item for key in left for item in differences(left[key], right[key], prefix+(key,))]
    if isinstance(left, list):
        if len(left) != len(right):
            return [prefix]
        return [item for i, (a, b) in enumerate(zip(left, right)) for item in differences(a, b, prefix+(i,))]
    return [] if left == right else [prefix]


def moments_digest(domain, contract, ids, gram, rhs):
    data = domain + bytes.fromhex(contract) + len(ids).to_bytes(8, 'big')
    data += b''.join(bytes.fromhex(value) for value in sorted(ids))
    data += b''.join(int(value).to_bytes(16, 'big', signed=True) for value in gram+rhs)
    return sha(data)


checks = {}
source_records = {}
input_manifest = read(TASK / 'INPUT_MANIFEST.json')
loaded = {}
for name, info in input_manifest['files'].items():
    frozen = (TASK / 'inputs' / name).read_bytes()
    original = Path(info['source_path']).read_bytes()
    checks['input_original_bytes:' + name] = frozen == original and len(frozen) == info['bytes'] and sha(frozen) == info['sha256']
    loaded[name] = json.loads(frozen)
    source_records[name] = {'bytes': len(frozen), 'sha256': sha(frozen)}
checks['five_source_names'] = set(loaded) == {'common.json', 'rog_packet.json', 'colab_packet.json', 'actual_oracle.json', 'old_native_baseline.json'}

for manifest_name in ['PREPARE_SOURCE_MANIFEST.json', 'FIXTURE_MANIFEST.json']:
    for name, info in read(TASK / manifest_name)['files'].items():
        raw = (TASK / name).read_bytes()
        checks['frozen:' + name] = len(raw) == info['bytes'] and sha(raw) == info['sha256']
        if manifest_name == 'PREPARE_SOURCE_MANIFEST.json':
            checks['snapshot:' + name] = (TASK / 'first_source_snapshot' / name).read_bytes() == raw
for info in read(TASK / 'NATIVE_SOURCE_MANIFEST.json')['files']:
    raw = (REPO / info['path']).read_bytes()
    checks['native_snapshot:' + info['path']] = (len(raw) == info['bytes'] and sha(raw) == info['sha256'] and (TASK / info['snapshot']).read_bytes() == raw)

request_raw = (TASK / 'fixture/native_input.json').read_bytes()
request = json.loads(request_raw)
expected = read(TASK / 'fixture/expected.json')
prepared = read(TASK / 'fixture/preparation.json')
common = loaded['common.json']
oracle = loaded['actual_oracle.json']
old_native = loaded['old_native_baseline.json']
checks['request_raw_sha_and_canonical_encoding'] = sha(request_raw) == expected['request_sha256'] == prepared['input_sha256'] and canonical(request)+b'\n' == request_raw
checks['request_schema_only_numeric_input'] = (
    set(request) == {'profile', 'provenance', 'contract', 'prior', 'config', 'shards'}
    and set(request['provenance']) == {'common_sha256', 'packet_sha256', 'canonical_candidate_sha256'}
    and set(request['contract']) == {'encoder_digest', 'feature_schema_digest', 'normalization_digest', 'target_units_digest', 'generation', 'feature_width', 'action_ids'}
    and set(request['prior']) == {'cell_id', 'head_digest', 'weights_q24', 'bias_q24', 'abstain_threshold_q24'}
    and set(request['config']) == {'regularization_q24', 'maximum_delta_squared_q48_decimal', 'maximum_per_action_error_q24'}
    and all(set(shard) == {'sample_ids', 'gram_q48_decimal', 'rhs_q48_decimal'} for shard in request['shards'])
    and len(request['shards']) == 2
)
checks['fixed_config'] = request['config'] == {'regularization_q24': Q//16, 'maximum_delta_squared_q48_decimal': str(4*Q*Q), 'maximum_per_action_error_q24': 256}
checks['actual_binding'] = (request['provenance'] == old_native['provenance'] and request['provenance']['common_sha256'] == sha(canonical(common))
    and request['provenance']['canonical_candidate_sha256'] == oracle['candidate_sha256'] == sha(canonical(oracle['candidate']))
    and oracle['source_sha256'] == common['source_sha256'] and oracle['passed'] and all(oracle['checks'].values()))
checks['expected_old_native_same_candidate'] = expected['expected_candidate'] == old_native['candidate']
checks['contract_prior_objective_equal_actual_old'] = all(expected[key] == old_native[key] for key in ['contract_digest', 'prior_digest', 'objective_digest'])
checks['preparation_no_native_claim'] = prepared['passed'] and prepared['native_executed'] is False and prepared['raw_rows_loaded'] is False and prepared['generator_seeds_loaded'] is False

readback = read(TASK / 'theory/SHARD_READBACK.first.json')
all_ids = []
grams = []
rhss = []
role_results = {}
domain = b'hepta.head-moments.sdd-declared.q48.v1\0'
for index, role in enumerate(['rog', 'colab']):
    shard = request['shards'][index]
    packet = loaded[role + '_packet.json']
    body = packet['body']
    allocation = common['roles'][role]
    ids = [sha(canonical({'epoch': common['epoch'], 'index': allocation['offset'] + i})) for i in range(allocation['count'])]
    checks[role + ':packet_identity_and_allocation'] = (request['provenance']['packet_sha256'][index] == source_records[role+'_packet.json']['sha256'] == sha(canonical(packet))
        and packet['body_sha256'] == sha(canonical(body)) and body['common_sha256'] == sha(canonical(common))
        and body['sample_ids'] == shard['sample_ids'] == ids and len(ids) == 384
        and body['local_from_canonical'] == allocation['local_from_canonical'])
    g = [int(x) for x in shard['gram_q48_decimal']]
    t = [int(x) for x in shard['rhs_q48_decimal']]
    gc = [[Fraction(g[i*9+j], Q*Q) for j in range(9)] for i in range(9)]
    tc = [[Fraction(t[a*9+i], Q*Q) for a in range(3)] for i in range(9)]
    local_g = [[Fraction(x) for x in row] for row in body['gram']]
    local_t = [[Fraction(x) for x in row] for row in body['rhs']]
    transform = [[Fraction(x) for x in row] for row in body['local_from_canonical']]
    checks[role + ':forward_affine_all_gram_rhs_entries'] = mm(mm(transform, gc), trans(transform)) == local_g and mm(transform, tc) == local_t
    reference = readback['roles'][role]
    checks[role + ':independent_saved_readback_same_statistics'] = (g == [int(x) for row in reference['canonical_gram_q48'] for x in row]
        and t == [int(reference['canonical_rhs_q48_feature_major'][i][a]) for a in range(3) for i in range(9)])
    margins = [g[i*9+i] - sum(abs(g[i*9+j]) for j in range(9) if i != j) for i in range(9)]
    local_margins = [local_g[i][i] - sum(abs(local_g[i][j]) for j in range(9) if i != j) for i in range(9)]
    checks[role + ':margins_and_domain_digest'] = (min(margins) >= 0 and expected['shards'][index] == {
        'sample_count':384, 'minimum_diagonal_margin_q48_decimal':str(min(margins)),
        'moments_digest':moments_digest(domain, expected['contract_digest'], ids, g, t)}
        and prepared['role_checks'][role]['local_minimum_margin_normalized'] == str(min(local_margins))
        and prepared['role_checks'][role]['local_is_sdd'] == (min(local_margins) >= 0))
    role_results[role] = {'local_minimum_margin':str(min(local_margins)), 'canonical_minimum_margin':str(Fraction(min(margins),Q*Q)), 'sample_ids_json_bytes':len(canonical(ids))}
    all_ids += ids
    grams.append(g)
    rhss.append(t)
g = [sum(column) for column in zip(*grams)]
t = [sum(column) for column in zip(*rhss)]
checks['merge_complete_stats'] = (list(map(str,g)) == expected['gram_q48_decimal'] == old_native['gram_q48_decimal']
    and list(map(str,t)) == expected['rhs_q48_decimal'] == old_native['rhs_q48_decimal']
    and len(all_ids) == len(set(all_ids)) == oracle['candidate']['n'] == 768)
checks['merge_domain_identity'] = (moments_digest(domain,expected['contract_digest'],all_ids,g,t) == expected['statistics_digest']
    and moments_digest(b'hepta.head-learning.statistics.q48.v1\0',expected['contract_digest'],all_ids,g,t) == expected['old_row_witness_statistics_digest'] == old_native['statistics_digest']
    and expected['statistics_digest'] != old_native['statistics_digest'])
weights = [[Fraction(x) for x in row] for row in expected['exact_weights']]
prior = [[Fraction(x) for x in row] for row in common['prior']]
checks['frozen_exact_solution_normal_equations_not_resolved'] = (expected['exact_weights'] == oracle['candidate']['weights'] and all(
    sum(Fraction(g[i*9+j],Q*Q)*weights[j][a] for j in range(9)) + 48*(weights[i][a]-prior[i][a]) == Fraction(t[a*9+i],Q*Q)
    for i in range(9) for a in range(3)))
for filename, path, replacement in [('bad_asymmetric_input.json',('shards',0,'gram_q48_decimal',1),str(grams[0][1]+1)), ('bad_sdd_input.json',('shards',0,'gram_q48_decimal',0),'0')]:
    bad = read(TASK/'fixture'/filename)
    checks['single_frozen_perturbation:'+filename] = differences(request,bad) == [path] and bad['shards'][0]['gram_q48_decimal'][path[-1]] == replacement

result = {
    'schema':'hepta.stats-only.independent-frozen-readback.v1', 'passed':all(checks.values()), 'checks':checks,
    'inputs':source_records, 'request':{'bytes':len(request_raw),'sha256':sha(request_raw)},
    'source_sha256':sha((TASK/'stats_conformance.py').read_bytes()),
    'protocol_sha256':sha((TASK/'STATS_PROTOCOL.zh-CN.md').read_bytes()),
    'native_source_manifest_sha256':sha((TASK/'NATIVE_SOURCE_MANIFEST.json').read_bytes()),
    'roles':role_results, 'merged_statistics_digest':expected['statistics_digest'],
    'old_native_candidate_head_digest':old_native['candidate']['head_digest'],
    'native_executed':False, 'solver_run':False, 'row_generation':False,
    'scope':'Frozen-source and actual-statistics readback, exact forward affine and normal-equation evaluation only. This is not new native execution or source-truth authentication.',
}
with OUT.open('x') as handle:
    json.dump(result,handle,indent=2,ensure_ascii=False)
    handle.write('\n')
print(json.dumps({'passed':result['passed'],'checks':len(checks),'failures':[k for k,v in checks.items() if not v], 'output':str(OUT)},ensure_ascii=False))
if not result['passed']:
    raise SystemExit(1)

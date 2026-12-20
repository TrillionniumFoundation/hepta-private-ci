"""Independent saved-byte/Fraction review; no prepared controller is imported."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import io
import json
import lzma
import math
import zipfile

ROOT = Path('/workspace/scratch/722d298732ac/.audit_tmp')
OLD = ROOT / 'p50_all_floor_column_generation_v1/actual_local_one'
OUT = ROOT / 'p50_episode_mixture_runtime_peer_v1'
checks = []
pins = []
sha = lambda b: hashlib.sha256(b).hexdigest()
frac = lambda p: F(int(p[0]), int(p[1]))
pair = lambda q: [str(q.numerator), str(q.denominator)]


def ck(name, value):
    checks.append({'name': name, 'passed': bool(value)})
    if not value:
        raise AssertionError(name)


def load(name):
    data = (OLD / name).read_bytes()
    pins.append({'path': str(OLD / name), 'bytes': len(data), 'sha256': sha(data)})
    return json.loads(data)


mapping = {'public_history': load('MAPPING_PUBLIC.original.json'),
           'actor_feature': load('MAPPING_FEATURE.original.json')}
catalog, certificates = load('COLUMN_CATALOG.json'), load('CERTIFICATES.json')
cache, result = load('EXP_CACHE.original.json'), load('RESULT.json')
ck('same leaves and quality inequalities', mapping['public_history']['leaves'] == mapping['actor_feature']['leaves']
   and mapping['public_history']['greater_equal_inequalities'] == mapping['actor_feature']['greater_equal_inequalities'])
ck('all fixed saved text qualities exactly one', all(frac(r['quality'][0]) == 1 for r in mapping['public_history']['leaves']))
exps = {r['reward_q32_raw']: (F(int(r['lower_grid_integer']), 1 << 192),
                           F(int(r['upper_grid_integer']), 1 << 192)) for r in cache['rows']}
ck('408 cached endpoints only', len(exps) == 408 and cache['center_q32_raw'] == 2662452046)
archive_path = ROOT / 'originals_59_failed_prefix.zip.xz'
xz = archive_path.read_bytes()
decoder = lzma.LZMADecompressor(memlimit=64 << 20)
zip_raw = decoder.decompress(xz, max_length=32 << 20)
ck('bounded one XZ stream', decoder.eof and not decoder.unused_data and len(zip_raw) == 23360175)
pins.append({'path': str(archive_path), 'bytes': len(xz), 'sha256': sha(xz)})
framed = lambda parts: b''.join(len(p).to_bytes(8, 'big') + p for p in parts)
mask = bytes.fromhex('0000803f' * 4)
keys, roots, groups = {}, [], {'public_history': {}, 'actor_feature': {}}
with zipfile.ZipFile(io.BytesIO(zip_raw)) as archive:
    manifest_raw = archive.read('ARTIFACT_MANIFEST.json')
    manifest = json.loads(manifest_raw)
    ck('original failed manifest raw pin', hashlib.sha1(b'blob ' + str(len(manifest_raw)).encode() + b'\0' + manifest_raw).hexdigest()
       == '517e156e99424ebc154893fcdf105968db73d5c2')
    member_pins = {r['name']: r for r in manifest['files']}
    def member(name):
        data = archive.read(name)
        p = member_pins[name]
        ck('member ' + name, len(data) == p['bytes'] and sha(data) == p['sha256'])
        return data
    for c in range(8):
        tree = json.loads(member(f'train_candidate/tree_{c:02}.json'))
        payloads = tree['payloads']
        storage = tree['payload_storage']
        bundle = member(storage['bundle']['name'])
        ck(f'payload shape {c}', len(payloads) == len(storage['offsets']) == 76
           and len(tree['policy_nodes']) == 9 and len(tree['leaves']) == 73)
        bodies = []
        for j, p in enumerate(payloads):
            start = storage['offsets'][j]
            end = start + p['bytes']
            ck(f'payload segment {c}/{j}', start == (0 if j == 0 else storage['offsets'][j-1] + payloads[j-1]['bytes'])
               and end <= len(bundle) and sha(bundle[start:end]) == p['sha256'])
            bodies.append(bundle[start:end])
        ck(f'full bundle consumed {c}', storage['offsets'][-1] + payloads[-1]['bytes'] == len(bundle))
        h0 = bytes.fromhex(tree['policy_nodes'][0]['state_f32_hex'])
        root_key = framed([h0, mask])
        roots.append(root_key)
        for n, node in enumerate(tree['policy_nodes']):
            ck(f'legal observed shape {c}/{n}', node['legal_actions'] == list(range(5))
               and node['completed_modalities'] == [True]*4 and node['remaining_refines'] == (2 if n == 0 else 1))
            h = bytes.fromhex(node['state_f32_hex'])
            feature = h + bytes.fromhex('0000803f00000000' if n == 0 else '0000003f0000003f') + mask
            public = root_key if n == 0 else framed([h0, mask, bytes([(n-1)//2]), bodies[4+9*(n-1)]])
            ck(f'public saved digest {c}/{n}', sha(public) == node['public_history_sha256'])
            for domain, key in [('public_history', public), ('actor_feature', feature)]:
                keys[domain, c, n] = key
                groups[domain].setdefault(key, []).append((c,n))
        for j, leaf in enumerate(tree['leaves']):
            row = mapping['public_history']['leaves'][73*c+j]
            ck(f'leaf mapping {c}/{j}', row['path'] == leaf['path'] and row['reward_q32_raw'] == leaf['reward_q32_raw']
               and row['quality'] == [payloads[k]['quality'] for k in leaf['payload_ids']])
ck('eight different complete public roots', len(set(roots)) == 8)
ck('64 public and 40 feature groups', len(groups['public_history']) == 64 and len(groups['actor_feature']) == 40)
ck('no hidden context feature merge', all(len({c for c,n in v}) == 1 for v in groups['actor_feature'].values()))


def u_from_table(table):
    ck('D16 positive P50 table', len(table) == 9 and all(len(r) == 5 and sum(r) == 16
       and all(type(x) is int and 1 <= x <= 10 for x in r)
       and all(2*r[i]+r[j] <= 22 for i in range(5) for j in range(5) if i != j) for r in table))
    root_probs = [F(x,16) for x in table[0]]
    u = root_probs[:]
    for n in range(1,9):
        u.extend(root_probs[(n-1)//2] * F(x,32) for x in table[n])
    return u


def check_rows(m,u,c,floors):
    for row in m['equalities']:
        terms = row['terms']
        if terms and terms[0][0]//45 == c:
            ck('full flow/alias row', sum((F(int(a),int(b))*u[j-c*45] for j,a,b in terms),F()) == frac(row['rhs']))
    for row in m['greater_equal_inequalities']:
        terms = row['terms']
        if terms and terms[0][0]//45 == c and (floors or row['kind'] != 'quality'):
            ck('full minmass/floor row', sum((F(int(a),int(b))*u[j-c*45] for j,a,b in terms),F()) >= frac(row['rhs']))
    for n in range(9):
        reach = sum(u[n*5:(n+1)*5],F())
        ck('mixed homogeneous P50', reach > 0 and all(16*u[n*5+a] <= 10*reach for a in range(5))
           and all(16*(2*u[n*5+a]+u[n*5+b]) <= 22*reach for a in range(5) for b in range(5) if a != b))


def evaluate_saved(m,u,c):
    qs = [F() for _ in range(4)]
    costs = [F(),F()]
    probabilities = []
    for leaf in m['leaves'][73*c:73*(c+1)]:
        p = frac(leaf['chance'])*u[leaf['variable']-45*c]
        probabilities.append(p)
        for j in range(4): qs[j] += p*frac(leaf['quality'][j])
        for j in range(2): costs[j] += p*exps[leaf['reward_q32_raw']][j]
    ck('all 73 leaf probabilities sum one', sum(probabilities,F()) == 1 and all(p >= 0 for p in probabilities))
    return qs,costs,probabilities


catalog_by = {(r['domain'],r['context']):r['columns'] for r in catalog['roots']}
summaries, total_policy, total_slack = [],0,0
global_cost = {d:[F(),F()] for d in mapping}
for cert in certificates['complete_roots_only']:
    domain,c = cert['domain'],cert['context']
    m = mapping[domain]
    floors = [None]*4
    for row in m['greater_equal_inequalities']:
        if row['kind'] == 'quality' and row['context'] == c: floors[row['modality']] = frac(row['rhs'])
    ck('same four original floor entries', [pair(x) for x in floors] == cert['original_kappa'])
    ck('text original floor one', floors[0] == 1)
    compiled = {}
    for col in catalog_by[domain,c]:
        if col['kind'] == 'slack':
            total_slack += 1
            j=int(col['id'].split(':')[1])
            ck('slack has no policy counts or probability', col['counts'] is None and frac(col['cost']) == frac(col['upper_cost']) == 0
               and [frac(x) for x in col['quality']] == [F(-int(i==j)) for i in range(4)])
            continue
        total_policy += 1
        u = u_from_table(col['counts'])
        for n in range(9):
            for j in range(n):
                if keys[domain,c,n] == keys[domain,c,j]: ck('full-key column alias',col['counts'][n] == col['counts'][j])
        check_rows(m,u,c,False)
        qs,costs,ps = evaluate_saved(m,u,c)
        ck('all catalog measures match saved', [pair(x) for x in qs] == col['quality']
           and pair(costs[0]) == col['cost'] and pair(costs[1]) == col['upper_cost'])
        compiled[col['id']] = (u,qs,costs,ps)
    basis = [(col,frac(w)) for col,w in zip(cert['basis'],cert['basis_values'])]
    selected = [(col,w) for col,w in basis if col['kind']=='policy' and w>0]
    ck('support and mass',len(selected) in (1,2) and sum((w for _,w in selected),F())==1)
    u = [sum((w*compiled[col['id']][0][j] for col,w in selected),F()) for j in range(45)]
    ck('all saved 45 mixed occupancy', [pair(x) for x in u] == cert['primal_occupancy'])
    check_rows(m,u,c,True)
    qs,costs,ps = evaluate_saved(m,u,c)
    ck('mixed cost and floor match', [pair(x) for x in qs] == cert['quality'] and [pair(x) for x in costs] == cert['cost_interval_same_primal'])
    ck('linear whole-policy law', all(ps[j] == sum((w*compiled[col['id']][3][j] for col,w in selected),F()) for j in range(73)))
    post=[]
    for n in range(9):
        r = sum(u[5*n:5*n+5],F())
        alpha=[w*sum(compiled[col['id']][0][5*n:5*n+5],F())/r for col,w in selected]
        behavior=[u[5*n+a]/r for a in range(5)]
        ck('Bayes behaviorization',sum(alpha,F())==1 and all(behavior[a]==sum((alpha[j]*F(col['counts'][n][a],16)
           for j,(col,w) in enumerate(selected)),F()) for a in range(5)))
        post.append((alpha,behavior))
    for n in range(9):
        for j in range(n):
            if keys[domain,c,n]==keys[domain,c,j]: ck('alias posterior and behavior',post[n]==post[j])
    denominator=math.lcm(*(w.denominator for _,w in selected))
    weights=[w.numerator*(denominator//w.denominator) for _,w in selected]
    bits=(denominator-1).bit_length()
    fail=F(2**bits-denominator,2**bits)**64 if denominator>1 else F()
    ck('bounded-rejection probability range',0 <= fail < F(1,2**64))
    member_diffs=[{'id':col['id'],'weight':pair(w),'floor_differences':[pair(qs2-floors[m])
                  for m,qs2 in enumerate(compiled[col['id']][1])]} for col,w in selected]
    summaries.append({'domain':domain,'context':c,'denominator':denominator,'integer_weights':weights,
                      'support':len(selected),'member_floor_differences':member_diffs,
                      'mixture_floor_slack':[pair(qs[j]-floors[j]) for j in range(4)],
                      'unknown_probability_iid_bits_64':pair(fail),
                      'full_law_text_floor_shortfall_if_UNKNOWN_scores_zero':pair(-fail)})
    for j in range(2):global_cost[domain][j]+=costs[j]/8
ck('complete 69 policy and 64 slack catalog',total_policy==69 and total_slack==64)
prior=[]
for domain,costs in global_cost.items():
    ck('global cost uses one eighth exactly', [pair(x) for x in costs]==result['global_cost_bounds'][domain]['cost_interval'])
    ss=sorted([r for r in summaries if r['domain']==domain],key=lambda x:x['context'])
    success=[1-frac(r['unknown_probability_iid_bits_64']) for r in ss]
    weights=[s/sum(success,F()) for s in success]
    ck('global success conditions change prior',any(x!=F(1,8) for x in weights))
    prior.append({'domain':domain,'P_success':pair(sum(success,F())/8),
                  'P_context_given_sampler_success':[pair(x) for x in weights],
                  'all_equal_one_eighth':all(x==F(1,8) for x in weights)})
report={'schema':'p50-episode-mixture-independent-saved-data-review-v1','passed':True,
        'input_pins':pins,'check_count':len(checks),'policy_columns':total_policy,'slack_columns':total_slack,
        'roots':summaries,'global_success_conditioning':prior,
        'global_cost_intervals':{d:[pair(x) for x in v] for d,v in global_cost.items()},
        'prepared_controller_imported_or_run':False,'LP_DP_exp_log_model_or_rng_calls':0,
        'fresh_target_quality_scoring':False,'global_optimality_reproved_from_full_pricing':False}
(OUT/'REPORT.json').write_text(json.dumps(report,sort_keys=True,separators=(',',':'))+'\n')
(OUT/'CHECKS.json').write_text(json.dumps({'passed':True,'checks':checks},sort_keys=True,separators=(',',':'))+'\n')
print(json.dumps({'passed':True,'checks':len(checks),'policy_columns':total_policy,'slack_columns':total_slack,
                  'prepared_controller_run':False,'domains_global_prior_changed':[r['domain'] for r in prior]},sort_keys=True))

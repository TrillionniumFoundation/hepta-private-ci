"""Independent saved-output audit; no model, optimizer, task or generator import."""
import gzip, hashlib, io, json, math, tarfile, time
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
import numpy as np

BASE = Path('/tmp/hepta-challenge128-frozen-endpoint-2a7-v1')
OUT = Path('/tmp/hepta-root-evidence-2a7/CHALLENGE128_INDEPENDENT_SAVED_REVIEW.json')
ARMS = ('parent', 'robust_f32', 'raw_autograd_f32', 'reachable_repair_f32')
LAWS = ('independent', 'learned')

def need(ok, message):
    if not ok: raise AssertionError(message)

def sha(data): return hashlib.sha256(data).hexdigest()
def frac(pair):
    n, d = (int(v, 16) for v in pair)
    need(d > 0, 'positive fraction denominator')
    return F(n, d)
def word(v):
    need(type(v) in (int, float) and math.isfinite(v), 'finite numeric word')
    x = float(v)
    need(type(v) != int or int(x) == v, 'exact integer conversion')
    return F(x)

def verify_stats(values, report, label):
    n = len(values); mean = sum(values, F()) / n
    need(frac(report['mean_exact']) == mean and report['mean'] == float(mean), label + ' mean')
    need(report['n'] == n, label + ' n')
    for key, op in [('negative_roots', lambda x: x < 0), ('positive_roots', lambda x: x > 0), ('zero_roots', lambda x: x == 0)]:
        need(report[key] == sum(op(x) for x in values), label + key)
    need(frac(report['minimum_exact']) == min(values) and frac(report['maximum_exact']) == max(values), label + ' extrema')
    variance = sum(((x - mean)**2 for x in values), F()) / (n - 1)
    need(frac(report['sample_variance_exact']) == variance, label + ' variance')
    need(report['statistical_test'] is False and report['alpha_allocated'] == '0', label + ' scope')
    return {k: report[k] for k in ['mean','minimum','maximum','negative_roots','positive_roots','zero_roots']}

def main():
    started = time.monotonic(); count = Counter()
    pb = (BASE/'PROTOCOL_FROZEN.json').read_bytes()
    need(sha(pb) == '2a4aff85f9baf702b2920dfe7a2ef8601ef498c04867432f1703d91db0cb411b', 'protocol pin')
    protocol = json.loads(pb)
    rb = (BASE/'run/RESULT.json').read_bytes()
    need(sha(rb) == 'c100b09f59a7c3b8132ec97f7f8e6e07432aedc95d6eebf19948d9c883be4dc1', 'result pin')
    result = json.loads(rb)
    need(result['status'] == 'COMPLETED' and tuple(result['checkpoint_arms']) == ARMS, 'complete fixed four arms')
    mb = (BASE/'SCIENTIFIC_OUTPUT_MANIFEST.json').read_bytes()
    need(sha(mb) == '85e4315da6468614170057110cbe07ee58e48791323b022a755952f73b629572', 'manifest pin')
    manifest = json.loads(mb); seen = set()
    for row in manifest['files']:
        name = row['path']; need(name not in seen and not Path(name).is_absolute() and '..' not in Path(name).parts, 'unique relative path'); seen.add(name)
        b = (BASE/name).read_bytes(); need(len(b) == row['bytes'] and sha(b) == row['sha256'], 'file pin ' + name)
        count['manifest_files'] += 1; count['manifest_bytes'] += len(b)
    need(count['manifest_files'] == manifest['file_count'] == 333 and count['manifest_bytes'] == manifest['bytes'] == 20702437, 'complete output files')
    ib = (BASE/'INPUT_MANIFEST.json').read_bytes()
    need(sha(ib) == protocol['input_manifest_sha256'] == result['input_manifest_sha256'], 'input manifest pin')
    for row in json.loads(ib)['files']:
        b = (BASE/row['path']).read_bytes(); need(len(b) == row['bytes'] and sha(b) == row['sha256'], 'input pin'); count['input_files'] += 1
    for name, digest in protocol['source_pins'].items():
        need(sha((BASE/name).read_bytes()) == digest, 'source pin'); count['source_files'] += 1
    known = [json.loads(x) for x in (BASE/'inputs/known_signatures.jsonl').read_text().splitlines()]
    need(len(known) == len(set(known)) == 3696, '3696 unique historical signatures'); known = set(known)
    proposals = [json.loads(x) for x in (BASE/'run/PROPOSALS.private.jsonl').read_text().splitlines()]
    public = json.loads(gzip.decompress((BASE/'run/ALL_PUBLIC_WORLDS_BEFORE_EVALUATION.private.json.gz').read_bytes()))
    need(len(proposals) == len(public) == 128, 'all proposals and public worlds')
    public = {(r['split'],r['index']):r for r in public}; need(len(public) == 128, 'unique world slots')
    signatures = []
    for split in ('iid','ood'):
        group = [r for r in proposals if r['split'] == split]
        need([r['slot'] for r in group] == list(range(64)), 'first64 accepted slots')
        for r in group:
            need(r['accepted'] is True and r['signature'] not in known, 'history exclusion')
            need(json.loads(r['signature']) == {k:v for k,v in r['public'].items() if k not in ('id','packets','packet_sha256')}, 'physical signature')
            p = public[(split,r['slot'])]; need(p['public'] == r['public'] and p['signature'] == r['signature'], 'public proposal identity')
            signatures.append(r['signature'])
    need(len(set(signatures)) == 128, '128 actual unique new worlds')
    tape = (BASE/'run/ENTROPY_TAPE.private.bin').read_bytes(); tr = json.loads((BASE/'run/ENTROPY_COMPLETE.json').read_text())
    need(len(tape) == tr['bytes'] == 131072 and sha(tape) == tr['sha256'], 'entropy tape identity')
    before = json.loads((BASE/'run/ALL_WORLDS_SAVED_RECEIPT.json').read_text())
    need(before['before_any_Actor'] is True and before['Actor_calls'] == 0, 'saved-before-Actor receipt')
    roots = defaultdict(list); state_counts = defaultdict(Counter); bad_floor = defaultdict(list); bad_parent = defaultdict(list); seen_world = set()
    for archive in result['world_archives']:
        b = (BASE/'run'/archive['path']).read_bytes(); need(len(b) == archive['bytes'] and sha(b) == archive['sha256'], 'world archive hash')
        with tarfile.open(fileobj=io.BytesIO(b), mode='r:gz') as tf:
            members = tf.getmembers(); need(len(members) == len({m.name for m in members}) == 6 and all(m.isfile() for m in members), 'six regular unique members')
            blobs = {m.name:tf.extractfile(m).read() for m in members}
        cm = json.loads(blobs['WORLD_CONTENT_MANIFEST.json']); need(len(cm['files']) == 5, 'inner manifest complete')
        for row in cm['files']:
            b = blobs[row['path']]; need(len(b) == row['bytes'] and sha(b) == row['sha256'], 'inner file hash'); count['inner_file_hashes'] += 1
        inp = json.loads(gzip.decompress(blobs['INPUTS.private.json.gz'])); wr = json.loads(blobs['WORLD_RESULT.private.json'])
        key = (wr['split'],wr['index']); need(key not in seen_world, 'world once'); seen_world.add(key)
        need(inp['public'] == public[key]['public'] and wr['signature_sha256'] == sha(public[key]['signature'].encode()), 'world physical identity')
        n = len(inp['states']); root = inp['root']; need(n == wr['states'] and root == wr['root'] and 0 <= root < n, 'root/state extent')
        with np.load(io.BytesIO(blobs['FULL_FORWARD.private.npz']), allow_pickle=False) as z: forward = {k:z[k] for k in z.files}
        with np.load(io.BytesIO(blobs['EXACT_VALUE_INDICES.private.npz']), allow_pickle=False) as z: indices = {k:z[k] for k in z.files}
        table = [frac(x) for x in json.loads(gzip.decompress(blobs['EXACT_VALUE_TABLE.private.json.gz']))['table']]
        mask = np.asarray(inp['masks'],dtype=bool); need(mask.shape == (n,6) and np.array_equal(mask,forward['legal_masks']) and np.all(mask.any(axis=1)), 'masks')
        values = {}
        for arm in ARMS:
            q = forward[arm+'__q']; action = forward[arm+'__actions']
            need(q.shape == (n,6) and np.all(np.isfinite(q)), 'finite full scores')
            need(np.array_equal(action,np.argmax(np.where(mask,q,-np.inf),axis=1)), 'legal first argmax')
            count['saved_argmax_rows'] += n
            for law in LAWS:
                ix = indices[arm+'__'+law]; need(ix.shape == (n,) and all(int(j)<len(table) for j in ix), 'interned values')
                values[arm,law] = [table[int(j)] for j in ix]
        for law in LAWS:
            raw = inp['raw_laws'][law]; need(len(raw['edges']) == len(raw['terminal_rewards']) == n, 'full law')
            edges = []; rewards = []
            for i in range(n):
                need(len(raw['terminal_rewards'][i]) == 6 and len(raw['edges'][i]) == 3, 'action axis')
                rewards.append([word(x) for x in raw['terminal_rewards'][i]]); rows = {}
                for a in (1,2,3):
                    row = raw['edges'][i][a-1]; need(bool(row) == bool(mask[i,a]), 'legal continuation row')
                    if not row: continue
                    terms = []
                    for p,j,f in row:
                        need(type(j) is int and i<j<n and inp['states'][j]['tick'] == inp['states'][i]['tick']+1, 'topology/tick')
                        p,f = word(p),word(f); need(p>=0 and f>=0, 'nonnegative probability/fee'); terms.append((p,j,f))
                    total = sum((p for p,j,f in terms),F()); need(total>0,'positive row mass')
                    rows[a] = [(p/total,j,f) for p,j,f in terms]; count['all_action_edges'] += len(terms)
                edges.append(rows)
            count['law_graphs'] += 1
            for arm in ARMS:
                v = values[arm,law]; actions = forward[arm+'__actions']; ref = values['parent',law]
                for i in range(n):
                    a = int(actions[i]); rhs = rewards[i][a] if a in (0,4,5) else sum((p*(v[j]-f) for p,j,f in edges[i][a]),F())
                    need(v[i] == rhs, 'Bellman '+str(key)+arm+law+str(i))
                count['saved_bellman_rows'] += n
                report = wr['arms'][arm]['laws'][law]; delta = [x-y for x,y in zip(v,ref)]
                need(v[root] == frac(report['root_value_exact']) and delta[root] == frac(report['root_delta_exact']), 'root values')
                neg,pos = sum(x<0 for x in delta),sum(x>0 for x in delta)
                need(neg == report['negative_states'] and pos == report['positive_states'], 'state sign counts')
                need(float(min(delta)) == report['minimum_state_delta'] and float(max(delta)) == report['maximum_state_delta'], 'state extrema')
                count['saved_parent_comparison_rows'] += n
                for domain in (key[0],'all'):
                    roots[domain,arm,law].append(v[root]); state_counts[domain,arm,law]['negative'] += neg; state_counts[domain,arm,law]['positive'] += pos
            r,p,v = (values[a,law][root] for a in ('reachable_repair_f32','parent','robust_f32'))
            label = f'{key[0]}_{key[1]:02d}'
            if r < max(p,v): bad_floor[law].append(label)
            if r < p: bad_parent[law].append({'world':label,'delta':float(r-p),'exact':[hex((r-p).numerator),hex((r-p).denominator)]})
        count['states'] += n; count['worlds'] += 1
    need(count['states'] == result['complete_states'] == 56786, 'total states')
    need(count['saved_argmax_rows'] == result['new_actor_calls'] == 227144, 'original saved Actor output count')
    need(count['saved_bellman_rows'] == result['value_cost']['fresh_value_updates'] == 454288, 'Bellman row count')
    compact = {}
    for domain in ('iid','ood','all'):
        compact[domain] = {}; summary = result['summary'][domain]
        for law in LAWS:
            parent,robust,repair = (roots[domain,a,law] for a in ('parent','robust_f32','reachable_repair_f32'))
            compact[domain][law] = {'arms':{},'repair_root_floor':verify_stats([r-max(p,v) for r,p,v in zip(repair,parent,robust)],summary['repair_root_floor'][law],domain+law+'floor')}
            for arm in ARMS:
                absolute = roots[domain,arm,law]; report = summary['arms'][arm]['laws'][law]
                stats = verify_stats([a-p for a,p in zip(absolute,parent)],report,domain+law+arm)
                mean = sum(absolute,F())/len(absolute)
                need(frac(report['absolute_root_mean_exact']) == mean and report['absolute_root_mean'] == float(mean),'absolute mean')
                need(report['all_state_negative_count'] == state_counts[domain,arm,law]['negative'] and report['all_state_positive_count'] == state_counts[domain,arm,law]['positive'],'state aggregate')
                compact[domain][law]['arms'][arm] = {'absolute_root_mean':float(mean),'relative_parent':stats,'negative_states':report['all_state_negative_count']}
            for name,report in summary['planned_pairwise'].items():
                a,b = report['first'],report['second']; need(a in ARMS and b in ARMS,'fixed pair')
                verify_stats([x-y for x,y in zip(roots[domain,a,law],roots[domain,b,law])],report['laws'][law],domain+law+name)
    audit = {'schema':'independent-saved-fixed-endpoint-challenge128-review-v1','status':'PASS_SAVED_RESULTS_MATCH','scientific_result':'UNSEEN_ROOT_FLOOR_FAILED','protocol_sha256':sha(pb),'scientific_manifest_sha256':sha(mb),'saved_result_sha256':sha(rb),'review_source_sha256':sha(Path(__file__).read_bytes()),'counters':dict(count),'summary':compact,'repair_below_floor_worlds':dict(bad_floor),'repair_below_parent_worlds':dict(bad_parent),'new_actor_calls':0,'new_entropy_calls':0,'new_worlds':0,'training_calls':0,'checkpoint_changes':0,'new_alpha_allocated':'0','scope':'Independent file hashes, saved legal argmax, exact normalized-law Bellman substitutions, exact root/all-state and aggregate comparisons. No Actor replay or generator replay. Recorded timestamps do not independently prove execution order or entropy independence.','wall_seconds':time.monotonic()-started}
    OUT.write_text(json.dumps(audit,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'status':audit['status'],'scientific_result':audit['scientific_result'],'counters':audit['counters'],'floor_bad':dict(bad_floor),'wall_seconds':audit['wall_seconds'],'output':str(OUT)},ensure_ascii=False))

if __name__ == '__main__': main()

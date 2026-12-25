"""Inspect sealed prepare/train arrays and metadata; never import a model or read media/targets."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import array, hashlib, json, math, struct, sys

ROOT = Path('/home/qian-qi/work/ndu-risk-418b8fb2-20261225/natural_local_cpu600_v1/jobs')
PREP = ROOT/'prepare_v1/science'
TRAIN = ROOT/'train_v1/science'
PINS = {
    str(PREP/'FILE_MANIFEST.json'): '364f447e3163b0b9aa36856f77067af8e7b01e7fbdf7c2d217d8184ce622514b',
    str(PREP/'PREPARATION.json'): '08a02d5cca8fa6c6583f02f8448a419c4c18d0a4e6f0e4e2227c9c006343ba7f',
    str(TRAIN/'COMPLETE.json'): '42d0f5361bfc9bc84617d0305f6bb020ddf2fbf024c82a89b56f0bec4741c5a7',
}
seen = {}

def read(path, manifest=None):
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if str(path) in PINS:
        assert sha == PINS[str(path)], (path, sha)
    if manifest is not None:
        assert manifest == {'bytes':len(raw), 'sha256':sha}, path
    seen[str(path)] = {'bytes':len(raw), 'sha256':sha}
    return raw

def jread(path, manifest=None):
    return json.loads(read(path, manifest))

pm = jread(PREP/'FILE_MANIFEST.json')['files']
tm = jread(TRAIN/'FILE_MANIFEST.json')['files']
prepared = jread(PREP/'PREPARATION.json', pm['PREPARATION.json'])
complete = jread(TRAIN/'COMPLETE.json', tm['COMPLETE.json'])

def blocks(prefix):
    lay = jread(PREP/(prefix+'.json'), pm[prefix+'.json'])
    raw = read(PREP/(prefix+'.words'), pm[prefix+'.words'])
    assert hashlib.sha256(raw).hexdigest() == lay['sha256']
    out, offset = {}, 0
    for row in lay['blocks']:
        assert row['offset'] == offset
        piece = raw[offset:offset+row['bytes']]
        assert hashlib.sha256(piece).hexdigest() == row['sha256']
        values = array.array('f' if row['dtype']=='torch.float32' else 'd')
        values.frombytes(piece)
        if sys.byteorder != 'little': values.byteswap()
        assert len(values)==math.prod(row['shape']) and all(map(math.isfinite,values))
        out[row['name']] = values
        offset += row['bytes']
    assert offset == len(raw)
    return lay, out

def stat(a):
    return {'coordinates':len(a), 'nonzero':sum(x != 0 for x in a),
            'l2':math.sqrt(math.fsum(x*x for x in a)),
            'max_abs':max(map(abs,a),default=0), 'min':min(a), 'max':max(a)}

anchor_layout, anchor = blocks('checkpoints/anchor')
gradient = {}
for label in ('pooled','conditional'):
    layout, values = blocks('gradients/'+label)
    gradient[label] = {'blocks':{name:stat(v) for name,v in values.items()},
                       'l2':math.sqrt(math.fsum(x*x for v in values.values() for x in v)),
                       'projection_groups':{name:stat(values['projection.weight'][a:b]) for name,a,b in
                         [('state',0,16),('action',16,21),('feedback',21,37),('budget',37,40),('mask',40,44)]}}
proposals = {}
for name in prepared['candidate_order'][2:]:
    layout, values = blocks('checkpoints/'+name)
    changed, unchanged = {}, []
    for block, v in values.items():
        a = anchor[block]
        differences = [y-x for x,y in zip(a,v)]
        count = sum(x != 0 for x in differences)
        if count: changed[block] = {'coordinates_changed':count, 'delta_l2':math.sqrt(math.fsum(x*x for x in differences)), 'max_abs_delta':max(map(abs,differences))}
        else: unchanged.append(block)
    proposals[name] = {'update':layout['update'], 'changed':changed, 'unchanged':unchanged}

def actual_counts(word):
    p = [F.from_float(x) for x in struct.unpack('<5f',bytes.fromhex(word))]
    q = [11*x/sum(p) for x in p]
    n = [x.numerator//x.denominator for x in q]
    for i in sorted(range(5),key=lambda j:(-(q[j]-n[j]),j))[:11-sum(n)]: n[i]+=1
    return [x+1 for x in n]

def fraction(pair): return F(int(pair[0]),int(pair[1]))
def frec(v): return {'fraction':[str(v.numerator),str(v.denominator)], 'float':float(v)}

tree_reports, anchor_fees = {}, {}
for name in prepared['candidate_order'][1:]:
    hist, root_hist, depths = Counter(), Counter(), Counter()
    root_prob_ranges, child_state_counts, per_context_fee = [], [], []
    fee_equal = True
    for context in range(8,16):
        prefix = f'train/{name}/context_{context:02d}/'
        tree = jread(TRAIN/(prefix+'TREE.json'),tm[prefix+'TREE.json'])
        score = jread(TRAIN/(prefix+'SCORE.json'),tm[prefix+'SCORE.json'])
        assert len(tree['nodes'])==9 and len(tree['leaves'])==73
        for node in tree['nodes']:
            assert actual_counts(node['policy_f32_hex'])==node['counts']
            hist[tuple(node['counts'])]+=1
        root_hist[tuple(tree['nodes'][0]['counts'])]+=1
        root_p=struct.unpack('<5f',bytes.fromhex(tree['nodes'][0]['policy_f32_hex']))
        root_prob_ranges.append([min(root_p),max(root_p)])
        child_state_counts.append(len({n['physical_f64_hex'] for n in tree['nodes'][1:]}))
        fees = [fraction(v) for v in score['leaf_fees_exact']]
        if name=='memory_anchor': anchor_fees[context]=fees
        else: fee_equal &= fees==anchor_fees[context]
        expected_fee = sum((F(leaf['count'],1024)*fee for leaf,fee in zip(tree['leaves'],fees)),F(0))
        assert expected_fee == fraction(score['expected_fee_exact'])
        per_context_fee.append(expected_fee)
        for leaf in tree['leaves']: depths[leaf['depth']]+=F(leaf['count'],8*1024)
    average_fee = sum(per_context_fee,F(0))/8
    assert abs(float(average_fee)-complete['actual'][name]['expected_fee'])<1e-16
    tree_reports[name]={'counts_all_nodes':{str(k):v for k,v in hist.items()},
        'counts_root_nodes':{str(k):v for k,v in root_hist.items()},
        'root_probability_ranges':root_prob_ranges,
        'distinct_child_physical_states_per_context':child_state_counts,
        'depth_distribution':{str(k):frec(v) for k,v in depths.items()},
        'expected_fee':frec(average_fee),'leaf_fees_equal_anchor':fee_equal}
report={'schema':'natural-sealed-prepare-train-readonly-audit-v1',
 'scope':{'models_run':0,'gradient_computations':0,'media_payload_reads':0,'target_reads':0,'eval_reads':0},
 'anchor_blocks':{k:stat(v) for k,v in anchor.items()}, 'gradient':gradient,
 'proposals':proposals, 'actual_count16':tree_reports,
 'source_read_identities':seen,
 'selected':complete['selection']['decision']['selected_name']}
print(json.dumps(report,sort_keys=True,allow_nan=False))

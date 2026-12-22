"""Check exact saved CSV and summary; no transition or model recomputation."""
from pathlib import Path
from fractions import Fraction as F
import csv, hashlib, json, time
root = Path(__file__).resolve().parent
out = root / 'execution-v1'
start = time.monotonic()
for entry in json.loads((out/'OUTPUT_MANIFEST.json').read_text())['files']:
    p = out/entry['path']
    assert p.stat().st_size == entry['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest() == entry['sha256']
r = json.loads((out/'RESULT.json').read_text())
with (out/'EXACT_STEPS.csv').open() as f:
    rows = list(csv.DictReader(f))
assert [(int(x['candidate']),int(x['upper']),int(x['t'])) for x in rows] == [(c,u,t) for c in range(8) for u in range(4) for t in range(80)]
for c in range(8):
    for u in range(4):
        selected = rows[(4*c+u)*80:(4*c+u+1)*80]
        fn = nu = weighted = F(0)
        for x in selected:
            q = lambda k:F(x[k])
            fn += q('forcing_l1'); nu += q('native_pair_rounding_l1'); weighted += q('mass_bound')
            assert q('forcing_l1') <= q('sharp_bound') <= q('mass_bound') <= q('reference_mass')*q('unit_mass_max_bound')
            assert q('forcing_sum_bound') == fn and q('numeric_sum_bound') == nu
            assert q('observed_population_l1') <= fn+nu
        rr = r['paths'][4*c+u]
        assert rr['candidate'] == c and rr['upper'] == u
        for key,v in [('sum_forcing_l1',fn),('rigorous_native_to_ideal_error_bound',nu),('sum_population_weighted_bound',weighted),('final_observed_population_l1',F(selected[-1]['observed_population_l1']))]:
            assert F(rr[key]['exact']) == v
assert max(F(x['native_pair_rounding_l1']) for x in rows) == F(r['maxima']['nu_l1']['exact'])
assert F(r['maxima']['final_numeric_sum_bound']['exact']) < F('6.926e-15')
receipt = {'status':'passed','rows':len(rows),'paths':32,'exact_operator_recomputations':0,'model_calls':0,
    'result_sha256':hashlib.sha256((out/'RESULT.json').read_bytes()).hexdigest(),
    'reader_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'display_upper_bound_verified':'6.926e-15','wall_seconds':time.monotonic()-start}
with (root/'READBACK_CHECK.json').open('x') as f:
    json.dump(receipt,f,indent=2);f.write('\n')
print(json.dumps(receipt,indent=2))

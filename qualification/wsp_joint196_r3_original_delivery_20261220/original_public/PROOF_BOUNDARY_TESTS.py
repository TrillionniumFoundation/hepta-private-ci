"""Post-freeze synthetic boundary checks; no scientific input or Actor reads."""
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS',
            'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/'source'))
import numpy as np
from analytic_feasible_ray import construct,half_slack_bound,sqrt_upper

rows=[]
for q in (F(0),F(1,1<<1000),F(3,7),F(1<<1000),F(1)+F(1,1<<200)):
    upper=sqrt_upper(q)
    assert upper>=0 and upper*upper>=q
    rows.append({'case':'sqrt_enclosure','argument':str(q),'passed':True})
for a,b,c in ((F(1),F(-2),F(0)),(F(1),F(0),F(0)),(F(1),F(2),F(0)),
              (F(1,1<<100),F(-3),F(1,10)),(F(1,1<<100),F(3),F(1,10)),
              (F(1<<100),F(-3),F(10)),(F(1<<100),F(3),F(10))):
    bound=half_slack_bound(a,b,c)
    if bound is None:
        assert c==0 and b>=0
    else:
        for ratio in (F(0),F(1,2),F(1)):
            alpha=bound*ratio
            assert a+b*alpha-c*alpha*alpha>=a/2
    rows.append({'case':'half_slack_boundary','a':str(a),'b':str(b),'c':str(c),'passed':True})
for reference,direction,label in ((np.zeros(196),np.zeros(196),'zero_direction'),
                                  (np.zeros(196),np.ones(196),'zero_derivative'),
                                  (np.ones(196),np.ones(196),'ascending_direction')):
    try:
        construct({'reference':reference,'parent':np.zeros(196)},direction)
    except ValueError as error:
        assert str(error)=='saved direction does not strictly descend from reference'
    else:
        raise AssertionError('non-descending direction was accepted')
    rows.append({'case':label,'passed':True})
protocol=json.loads((ROOT/'PROTOCOL_FROZEN.json').read_bytes())
manifest_raw=(ROOT/'SOURCE_MANIFEST.json').read_bytes()
assert hashlib.sha256(manifest_raw).hexdigest()==protocol['source_manifest_sha256']
for item in json.loads(manifest_raw)['files']:
    raw=(ROOT/item['path']).read_bytes()
    assert len(raw)==item['bytes'] and hashlib.sha256(raw).hexdigest()==item['sha256']
report={'status':'passed','cases':rows,'all_frozen_sources_unchanged':True,
        'scope':'post-freeze synthetic mathematical boundary tests only',
        'real_scientific_inputs_read':0,'Actor_calls':0,'solver_calls':0,
        'scientific_candidates_constructed':0,
        'test_source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
with (ROOT/'PROOF_BOUNDARY_TESTS.json').open('x') as handle:
    json.dump(report,handle,sort_keys=True,indent=2);handle.write('\n')
print(json.dumps({'status':'passed','cases':len(rows),'all_frozen_sources_unchanged':True}))

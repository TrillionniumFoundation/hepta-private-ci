"""Regression for a finite large-edit norm bug found by independent review."""
import hashlib
import json
from pathlib import Path

import numpy as np

from compiler import Program,project_design,CompilationRefused
from qualify import fixture
from tight_bounds import TightLayer


HERE=Path(__file__).resolve().parent
base,_,_=fixture();layer=TightLayer(base.cells)
original=Program(np.zeros((4,6)))
design=np.stack([np.tile(np.eye(6)[j],(4,1)) for j in range(6)])
target_rows=np.zeros((4,6));target_rows[:,0]=1e200
records=[]
for budget in (1e201,np.inf):
    result=project_design(layer,original,design,target_rows.T,np.ones(4),maximum_change=budget)
    norm=result['minimum_equality_change_norm']
    assert np.isfinite(norm) and abs(norm/2e200-1)<1e-15
    records.append({'maximum_change':'infinity' if np.isinf(budget) else budget,
                    'reported_norm':norm,'expected_norm':2e200})
refused=[]
for name,rows,budget in [('too_small_budget',target_rows,1e199),
                        ('unrepresentable_total_norm',target_rows*1e108,np.inf)]:
    try:project_design(layer,original,design,rows.T,np.ones(4),maximum_change=budget)
    except CompilationRefused as error:refused.append({'case':name,'reason':str(error)})
    else:raise AssertionError('Expected refusal: '+name)
result={'status':'PASS','scope':'Generic projection arithmetic; not a physical target-control experiment',
        'compiler_sha256':hashlib.sha256((HERE/'compiler.py').read_bytes()).hexdigest(),
        'accepted':records,'refused':refused}
path=HERE/'LARGE_EDIT_VERIFICATION.json'
if path.exists():raise SystemExit('Refusing to overwrite LARGE_EDIT_VERIFICATION.json')
path.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))

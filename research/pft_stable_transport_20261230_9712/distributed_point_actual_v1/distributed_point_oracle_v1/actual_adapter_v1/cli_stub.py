"""Synthetic operator CLI only: no point core, model or coefficient array."""
import json
from pathlib import Path
import sys
request=json.loads(sys.stdin.buffer.read())
output=Path(request['output_directory'])
result={'status':'bounded_all_feasible_kappa_ideal_family','result_valid_for_claim':True,
        'work':{'stub_entries':1,'new_solver_calls_attempted':0,'new_solver_calls_completed':0},
        'synthetic_stub':True,'actual_solver_runs':0,'model_forwards':0,'NPZ_reads':0}
(output/'POINT_RESULTS.public.json').write_text(json.dumps(result,sort_keys=True)+'\n')
print(json.dumps({'synthetic_stub':True}))


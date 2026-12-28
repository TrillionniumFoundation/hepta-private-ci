"""Two finite valid-input contract checks; no model checkpoint, training or cloud calls."""
from __future__ import annotations
import hashlib
import importlib.util
import json
from pathlib import Path
import time

def main() -> None:
    base = Path(__file__).resolve().parent
    source = base / 'src/wsp_toolkit/linear_patch.py'
    assert hashlib.sha256(source.read_bytes()).hexdigest() == 'ca539f5996a9178e2b9dcadfe06fc0506427c4000a601cfecbd0e27508ed5716'
    start_wall, start_cpu = time.perf_counter_ns(), time.process_time_ns()
    spec = importlib.util.spec_from_file_location('pinned_wsp_linear_patch', source)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    import numpy as np
    fixtures = [
        ('full_rank_background', np.eye(2), np.eye(2), np.eye(2), 0.35),
        ('exact_background_null_direction', np.array([[1., 0.]]), np.array([[1.]]), np.array([[0., 1.]]), 0.5),
    ]
    rows = []
    for name, edit, target, background, frac in fixtures:
        got = module.nullspace_linear_patch(edit, target, background, null_frac=frac, ridge=0.01)
        dw = got['delta_w']
        stored = dw.astype(np.float64)
        edit_err = float(np.linalg.norm(edit @ stored.T - target) / np.linalg.norm(target))
        drift = float(np.mean(np.linalg.norm(background @ stored.T, axis=-1)))
        assert dw.dtype == np.float32 and np.isfinite(dw).all()
        if name == 'full_rank_background':
            assert drift > 0 and edit_err > 0
            exact_observation = 'Full rank background requires delta=0 for exact preservation; returned nonzero soft patch has positive background drift.'
        else:
            assert drift == 0 and edit_err > 0
            exact_observation = 'True null direction preserves the background, while positive ridge leaves nonzero edit residual.'
        rows.append({'name':name,'input':{'edit':edit.tolist(),'target':target.tolist(),'background':background.tolist(),'null_frac':frac,'ridge':0.01},'returned_delta_f32':dw.tolist(),'author_precast_diagnostics':got['diagnostics'],'stored_f32_diagnostics':{'edit_relative_error':edit_err,'background_mean_output_norm':drift},'observation':exact_observation})
    result = {'schema':'hepta-wsp-toolkit-linear-valid-input-qualification-v1','source_commit':'ca2afba7a241038b22952af3921e6131fb4e285f','source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'cases':rows,'cases_passed':len(rows),'numpy_version':np.__version__,'wall_ns':time.perf_counter_ns()-start_wall,'cpu_ns':time.process_time_ns()-start_cpu,'model_checkpoints':0,'model_forwards':0,'training_steps':0,'cloud_calls':0,'scope':'two finite contract fixtures, not full WeightBench or Hepta performance reproduction'}
    (base/'LINEAR_CONTRACT_QUALIFICATION_RESULT.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(result,allow_nan=False))

if __name__ == '__main__':
    main()

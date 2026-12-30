"""Same represented parameters: original Torch HCSN and independent NumPy port."""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
import datetime
import hashlib
import json
from pathlib import Path
import platform
import time
import numpy as np
import torch
from hcsn_upstream.config import HCSNConfig
from hcsn_upstream.model import HCSNStem
import hcsn_numpy


def main():
    start = time.perf_counter()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    raw = hcsn_numpy.make_parameters(8101, width=32, layers=2)
    variants = {'original':raw, 'drive_perturbed':hcsn_numpy.perturb(raw,8101)}
    inputs = np.random.default_rng(8102).normal(size=(4,8,8))
    cases = []
    for dtype, npdtype, tolerance in [(torch.float64,np.float64,1e-11),
                                     (torch.float32,np.float32,1e-5)]:
        x = inputs.astype(npdtype)
        for variant, parameters in variants.items():
            represented = {k:v.astype(npdtype) for k,v in parameters.items()}
            model = HCSNStem(HCSNConfig(width=32,layers=2,input_dim=8),dtype=dtype)
            model.load_state_dict({k:torch.from_numpy(v.copy()) for k,v in represented.items()},strict=True)
            model.eval()
            array_hidden = hcsn_numpy.hidden(x,represented)
            per_block = []
            current = x @ represented['input_projection.weight'].T + represented['input_projection.bias']
            for layer in range(2):
                prefix = f'blocks.{layer}.'
                weights = {k.removeprefix(prefix):v for k,v in represented.items() if k.startswith(prefix)}
                values = hcsn_numpy.block(current,weights,layers=2)
                current = values['hidden']
                per_block.append(values)
            if not np.array_equal(current,array_hidden):
                raise AssertionError('independent block extraction differs from public NumPy hidden')
            for mode in ['sequential','parallel']:
                with torch.inference_mode():
                    result = model(torch.from_numpy(x),return_edit_cache=True,scan_mode=mode)
                checks = []
                def compare(name,a,b):
                    aa,bb = np.asarray(a,dtype=np.float64),np.asarray(b,dtype=np.float64)
                    err = float(np.max(np.abs(aa-bb)))
                    scale = float(np.max(np.abs(bb)))
                    ok = bool(np.all(np.isfinite(aa)) and np.all(np.isfinite(bb))
                              and np.all(np.abs(aa-bb)<=tolerance+tolerance*np.abs(bb)))
                    checks.append({'name':name,'max_abs':err,'reference_max_abs':scale,
                                   'atol':tolerance,'rtol':tolerance,'passed':ok})
                    if not ok: raise AssertionError((variant,str(dtype),mode,name,err))
                compare('hidden',array_hidden,result['hidden'].cpu().numpy())
                for layer in range(2):
                    c=result['cache']['blocks'][layer]
                    compare(f'block{layer}_boundary',per_block[layer]['boundary'],c['b'].cpu().numpy())
                    compare(f'block{layer}_ready',per_block[layer]['ready'],c['ready'].cpu().numpy())
                    compare(f'block{layer}_hidden',per_block[layer]['hidden'],c['output'].cpu().numpy())
                digest = hashlib.sha256()
                for key in sorted(represented):
                    digest.update(key.encode()+b'\0'+represented[key].tobytes())
                cases.append({'torch_dtype':str(dtype),'numpy_input_dtype':str(x.dtype),
                              'numpy_output_dtype':str(array_hidden.dtype),'variant':variant,
                              'scan_mode':mode,'parameter_bytes_sha256':digest.hexdigest(),
                              'input_bytes_sha256':hashlib.sha256(x.tobytes()).hexdigest(),
                              'checks':checks})
    report = {'schema':'hcsn-torch-numpy-same-parameter-parity-v1','ok':True,
              'torch_version':torch.__version__,'numpy_version':np.__version__,
              'device':'cpu','input_shape':[4,8,8],'width':32,'layers':2,
              'parameter_seed':8101,'input_seed':8102,'cases':cases,
              'checks_passed':sum(len(x['checks']) for x in cases),
              'elapsed_seconds':time.perf_counter()-start,
              'observed_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'platform':platform.platform(),
              'sources':{name:hashlib.sha256(Path(name).read_bytes()).hexdigest()
                         for name in ['hcsn_numpy.py','hcsn_upstream/model.py','hcsn_upstream/config.py','hcsn_parity.py']},
              'scope':'Same represented inputs and weights; finite CPU parity with declared tolerance. NumPy port is F64-oriented and its F32-input states may widen. No training or quality improvement claim.'}
    Path('hcsn_parity_results.json').write_text(json.dumps(report,indent=2,sort_keys=True))
    print(json.dumps(report,sort_keys=True))

if __name__ == '__main__':
    main()

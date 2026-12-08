"""Reproduce the fixed-source financial/neural generator mismatch witness.

Read two already-audited source files from a pinned local Git object, load
them in a temporary directory, and evaluate the displayed operator identity.
No existing source, checkpoint, or branch is modified.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


REFERENCE = '951e6f06b6b5a0595a3714df7767426f8e71c546'
BASE = 'qualification/hcsn_reset_identification_20261204/hx_reset_bridge/native_source/'
FILES = ('theory/he_xiong_reference.py', 'contract-edit/contract_edit.py')


def main():
    here = Path(__file__).resolve().parent
    repository = here.parents[1]
    blobs = {name:subprocess.check_output(['git','show',REFERENCE+':'+BASE+name],cwd=repository)
             for name in FILES}
    with tempfile.TemporaryDirectory(prefix='hcsn-price-generator-audit-') as temporary:
        root = Path(temporary)
        for name, blob in blobs.items():
            target = root/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(blob)
        sys.path.insert(0,str(root/'contract-edit'))
        from contract_edit import prices, smooth_contract
        cell, error = smooth_contract(.6,premium=.08)
        observations = []
        for x in (.15,.4,.65,1.):
            call, loss = prices(cell,x)
            force = x+.1*call+.6*loss*loss/(loss*loss+.03*.03)
            neural_drift = .48-force
            equity, derivative = cell.equity(x), cell.equity_gradient(x)
            price_diffusion = cell.variance/2
            second = (cell.params.rate*equity-cell.drift*derivative-cell.source(x))/price_diffusion
            mismatch = (neural_drift-cell.drift)*derivative+(.004-price_diffusion)*second
            observations.append(dict(x=x,normalized_call=float(call),normalized_credit_loss=float(loss),
                force=float(force),neural_drift_at_control_zero=float(neural_drift),price_drift=cell.drift,
                price_diffusion=price_diffusion,neural_diffusion=.004,
                equity_pde_residual_under_neural_generator=float(mismatch)))
        record = dict(source_ref=REFERENCE,financial_parameters=vars(cell.params),boundary=cell.boundary,
            smooth_condition_error=error,observations=observations,
            source_sha256={name:hashlib.sha256(blob).hexdigest() for name,blob in blobs.items()},
            second_derivative_method='Original He-Xiong price ODE: (r*E-mu_H*E_x-g_H)/D_H')
    output = here/'price_generator_mismatch.json'
    output.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'output':str(output),'observations':len(observations),
                      'maximum_absolute_residual':max(abs(row['equity_pde_residual_under_neural_generator']) for row in observations)}))


if __name__=='__main__':
    main()

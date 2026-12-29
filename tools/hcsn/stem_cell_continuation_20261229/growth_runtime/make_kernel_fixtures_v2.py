"""Export actual HIA transition operands and results for sealed-kernel refinement."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REPO = Path('/tmp/hcsn_85cbbb4d4f72/hepta-current')
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO))
import numpy as np
from tools.hcsn.stem_cell_20261229 import dynamics
from tools.hcsn.stem_cell_20261229.model import Event, StemCell
from tools.hcsn.stem_cell_20261229.native import COEFFICIENT_NAMES, quantize
from native_loader import PinnedNative, sha


def main():
    artifact = Path('/tmp/hcsn_85cbbb4d4f72/stateful_owner_probe/native-build')
    names = ('hcsn_state_readout.so', 'hcsn_state_readout.core.json', 'build.json')
    bindings = {name: sha(artifact/name) for name in names}
    backend = PinnedNative(artifact, HERE/'evidence/kernel_native_v2', bindings)
    weights = np.load('/tmp/hcsn_85cbbb4d4f72/qualification_v3/adopted/weights.npy', allow_pickle=False)
    fixtures = []
    for risk, uncertainty in ((0., 0.), (1., .7), (.25, .5)):
        model = StemCell(weights, scope=f'kernel:{risk}:{uncertainty}', generation=2, backend=backend)
        state = model.initial_state()
        for dt in (0., .25, 1., 2., 16., 3600.):
            event = Event(risk=risk, uncertainty=uncertainty, dt=dt)
            signals = event.values()[:4]
            coeff = dynamics.coefficients(signals, dt)
            renewal = np.floor(np.stack([coeff[key] for key in COEFFICIENT_NAMES], axis=1) * (1 << 24)).astype("<i8")
            decay = quantize(np.broadcast_to(np.exp(-dt/np.asarray(dynamics.TAUS)), (4,3)))
            previous = quantize(np.r_[state.b, state.ready, state.memory.ravel()])
            result = model.step(event,state)
            next_state = quantize(np.r_[result.state.b, result.state.ready, result.state.memory.ravel()])
            fixtures.append(dict(event=vars(event), interval_micros=round(dt*1_000_000),
                before_q24=previous.tolist(), renewal_q24=renewal.tolist(), decay_q24=decay.ravel().tolist(),
                source_q24=quantize(signals).tolist(), after_q24=next_state.tolist(),
                renewal_row_sum_max=int(renewal[:,:3].sum(axis=1).max()),
                ready_row_sum_max=int(renewal[:,3:].sum(axis=1).max()),
                native_observations=backend.observations[-14:]))
            state=result.state
    backend.write_observations()
    report=dict(schema='hepta.hcsn.growth-runtime.kernel-fixtures.v1', bindings=bindings,
        native_calls=backend.native_calls, fixtures=fixtures, optimizer_steps=0, backward_calls=0,
        coefficient_scope='Host frozen analytic laws and exponential computations; actual HIA fixed-point transition')
    target=HERE/'evidence/HIA_KERNEL_FIXTURES_V2.json'
    target.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(path=str(target), sha256=sha(target), fixtures=len(fixtures),
        max_renewal_sum=max(x['renewal_row_sum_max'] for x in fixtures),
        max_ready_sum=max(x['ready_row_sum_max'] for x in fixtures))))


if __name__=='__main__':
    main()

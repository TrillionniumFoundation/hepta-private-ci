"""Exercise the native indexed quote and gradients on perturbed oscillator readings."""
from pathlib import Path
import json
import subprocess
import sys

import numpy as np
from scipy.integrate import solve_ivp

from moving.response import Cell
from moving.relay import Relay
from theory.return_map import ReturnMap


def replay(exe):
    cell = Cell(.001, True)
    model = ReturnMap(cell, 16384)
    rng = np.random.default_rng(481)
    runs = []
    for kick in [.018,.05]:
        sol = solve_ivp(model.rhs, (0.,1052.), [cell.b+kick,model.h0,0.], method="DOP853",
                        dense_output=True, max_step=.4, rtol=5e-10, atol=2e-12)
        assert sol.success
        t = np.linspace(959.,1035.,4097)
        offsets = [(t,t+dt) for dt in (15.8,16.,16.2)]
        runs.append(np.vstack([np.column_stack((sol.sol(a)[0],sol.sol(b)[0])) for a,b in offsets]))
    # Include the numerically challenging transition region, not just settled states.
    x = np.vstack([*runs, rng.uniform(.025,.075,(4096,2)),[[.05,.05]]])
    n = len(runs[0])
    noise = rng.uniform(-.0005,.0005,x.shape)
    noise[-1] = 0
    wire = np.column_stack((x,noise)).astype("<f8").tobytes()
    def invoke(payload):
        return subprocess.run([exe,"--relay"],input=payload,capture_output=True)
    rust = invoke(wire)
    rust.check_returncode()
    rec = np.frombuffer(rust.stdout,"<f8").reshape(len(x),8)
    out = dict(pairs=len(x),oscillator_pairs=2*n)
    for j,power in enumerate((8,12)):
        gate = Relay(power=power)
        q = gate.quote(x)*(1+noise)
        u,g,_ = gate.write(q,derivative=True)
        v = rec[:,2+3*j]
        grad = rec[:,3+3*j:5+3*j]
        error = float(np.max(abs(grad-g)))
        assert np.max(abs(q-rec[:,:2]))<1.e-12
        assert np.max(abs(v-u))<2.e-12 and error < 2.e-10
        assert v[:n].max() < .018 and v[n:2*n].min() > .05
        assert v[-1]==0 and (grad[-1]==0).all()
        out[str(power)] = dict(max_abs=float(np.max(abs(v-u))), max_partial=error,
                               low_max=float(v[:n].max()), high_min=float(v[n:2*n].min()))
    for bad in (wire[:-1],wire[:32]+np.array([np.nan,0.,0.,0.],"<f8").tobytes()):
        r = invoke(bad)
        assert r.returncode and not r.stdout
    return out


if __name__=="__main__":
    print(json.dumps(replay(Path(sys.argv[1]).resolve()), indent=2))

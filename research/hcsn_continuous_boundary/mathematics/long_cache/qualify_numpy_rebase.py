"""Million-tick FP32/FP64 FIFO observer qualification, with raw negatives.

The FIFO births are prescribed, positive, and bounded. This isolates the
cache arithmetic; it is not falsely called a million-tick trained network.
The separate Torch qualification advances the complete nonlinear network.
"""
import hashlib
import json
from pathlib import Path
import time

import numpy as np


def run(dtype,ages,steps):
    tau=.1;discount=.5;dt=tau/ages;cells=8
    remaining=(np.arange(ages)+.5)*dt
    weights64=np.exp(-discount*remaining)
    weights=weights64.astype(dtype)
    advance=dtype(np.exp(discount*dt))
    first,last=weights[0],weights[-1]
    phase=np.arange(257)[:,None]*.173+np.arange(cells)[None,:]*.31
    births=(.064/ages*(1+.2*np.sin(phase))).astype(dtype)
    fifo=np.zeros((ages,cells),dtype=dtype)
    mass=np.zeros(cells,dtype=dtype);weighted=mass.copy()
    old_mass=mass.copy();old_weighted=mass.copy();old_alive=True
    negative={};max_mass=max_weighted=max_after_mass=max_after_weighted=0.
    max_pre_mass=max_pre_weighted=0.
    started=time.perf_counter()
    for n in range(steps):
        slot=n%ages;release=fifo[slot].copy();hit=births[n%257]
        fifo[slot]=hit;pointer=(slot+1)%ages
        mass=mass-release+hit
        weighted=advance*(weighted-first*release)+last*hit
        if old_alive:
            old_mass=old_mass-release+hit
            old_weighted=advance*(old_weighted-first*release)+last*hit
        # True complete FIFO, evaluated in FP64 for the same stored births.
        ordered=np.concatenate((fifo[pointer:],fifo[:pointer]),axis=0).astype(np.float64)
        true_mass=ordered.sum(0);true_weighted=weights64@ordered
        max_mass=max(max_mass,float(np.max(abs(mass-true_mass))))
        max_weighted=max(max_weighted,float(np.max(abs(weighted-true_weighted))))
        if old_alive:
            error=float(np.max(abs(old_weighted-true_weighted)))
            for threshold in [1e-6,1e-3,1.,1000.]:
                key=str(threshold)
                if key not in negative and error>=threshold:
                    negative[key]=dict(tick=n+1,physical_time=(n+1)*dt,
                        maximum_weighted_error=error,old_weighted=old_weighted.tolist(),
                        true_weighted=true_weighted.tolist())
            if error>=1000:old_alive=False
        if pointer==0:
            max_pre_mass=max(max_pre_mass,float(np.max(abs(mass-true_mass))))
            max_pre_weighted=max(max_pre_weighted,float(np.max(abs(weighted-true_weighted))))
            mass=fifo.sum(0);weighted=weights@fifo
        max_after_mass=max(max_after_mass,float(np.max(abs(mass-true_mass))))
        max_after_weighted=max(max_after_weighted,float(np.max(abs(weighted-true_weighted))))
    tol=1e-12 if dtype==np.float64 else 2e-6
    assert max(max_mass,max_weighted,max_after_mass,max_after_weighted)<tol
    return dict(dtype=np.dtype(dtype).name,age_bins=ages,ticks=steps,physical_horizon=steps*dt,
        periodic_rebase_count=steps//ages,maximum_mass_error_before_rebase=max_mass,
        maximum_exponential_error_before_rebase=max_weighted,
        maximum_mass_error_after_optional_rebase=max_after_mass,
        maximum_exponential_error_after_optional_rebase=max_after_weighted,
        maximum_pre_rebase_mass_error=max_pre_mass,maximum_pre_rebase_exponential_error=max_pre_weighted,
        unrepaired_first_crossings=negative,tolerance=tol,runtime_seconds=time.perf_counter()-started)


def main():
    started=time.perf_counter();rows=[]
    for dtype in [np.float64,np.float32]:
        for ages,steps in [(8,1000000),(32,100000),(128,100000)]:
            row=run(dtype,ages,steps);rows.append(row)
            print(json.dumps(row),flush=True)
    root=Path(__file__).parent
    result=dict(schema='hcsn.periodic-age-rebase-million-tick.v1',success=True,
        scope='Prescribed bounded positive FIFO births; independent complete-FIFO reference at every tick. Two million-tick dtype runs and four 100k refinement runs. This isolates cache arithmetic and is not a claim of million-tick neural task performance.',
        canonical_discount=.5,refractory_delay=.1,channels=8,runs=rows,
        runtime_seconds=time.perf_counter()-started,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (root/'NUMPY_REBASE_RESULTS.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(success=True,runtime_seconds=result['runtime_seconds'])),flush=True)


if __name__=='__main__':main()

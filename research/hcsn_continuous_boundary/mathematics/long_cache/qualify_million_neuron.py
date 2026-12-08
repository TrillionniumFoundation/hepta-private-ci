"""A million actual scalar FV/FIFO ticks, with no autograd graph."""
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

import numpy_rebased

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'outer_stability'))
import fv_hysteresis


def main():
    steps=1000000
    drive=np.full(steps,-4.65);stage=np.zeros(steps,dtype=np.int8)
    results={};runs={}
    for name,module in [('direct_fifo',fv_hysteresis),('periodic_rebase',numpy_rebased)]:
        start=time.perf_counter()
        run=module.simulate(drive,stage,b0=-.4,record_stride=1000)
        results[name]={key:value for key,value in run.items() if key not in ['trace','active_final']}
        results[name]['runtime_seconds']=time.perf_counter()-start
        runs[name]=run
        np.savez_compressed(ROOT/('MILLION_NEURON_'+name+'.npz'),trace=run['trace'],active_final=run['active_final'])
        print(json.dumps(dict(mode=name,**results[name])),flush=True)
    a,b=runs['direct_fifo'],runs['periodic_rebase']
    error=float(np.max(abs(a['trace'][:,2:10]-b['trace'][:,2:10])))
    p_error=float(np.max(abs(a['active_final']-b['active_final'])))
    assert error<2e-8 and p_error<2e-10
    report=dict(schema='hcsn.million-actual-scalar-fv-rebase.v1',success=True,
        scope='One actual scalar centered-FV/B3/FIFO neuron, canonical constants and gains .7/14.5, fixed drive -4.65, FP64, one million forward ticks without autograd. This is one numerical long-horizon trajectory, not a general stability or task-performance theorem.',
        ticks=steps,physical_time=steps*.0125,record_stride=1000,runs=results,
        maximum_recorded_state_observation_difference=error,final_active_array_difference=p_error,
        source_sha256={str(p.relative_to(ROOT.parent)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__),ROOT/'numpy_rebased.py',ROOT.parent/'outer_stability/fv_hysteresis.py']})
    (ROOT/'MILLION_NEURON_RESULTS.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(success=True,recorded_difference=error,active_difference=p_error)),flush=True)


if __name__=='__main__':main()

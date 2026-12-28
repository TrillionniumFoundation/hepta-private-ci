"""Freeze exact source hashes and numerical checks of declared control models."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import sys
import time
import unittest
import numpy as np
from endpoint_controls import AffineScalarPath, AffineSharedPath, HomogeneousPath
from test_endpoint_controls import integrate_rk4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    paths = [root/name for name in ('endpoint_controls.py','test_endpoint_controls.py',
                                   'test_shared_affine.py','qualify_endpoint_controls.py')]
    before = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    args.output.mkdir(parents=True,exist_ok=False)
    log = io.StringIO()
    start = time.perf_counter()
    suite = unittest.defaultTestLoader.discover(str(root),pattern='test_*.py')
    result = unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    test_seconds = time.perf_counter()-start
    (args.output/'tests.txt').write_text(log.getvalue())
    experiments = []
    for x,y,horizon in (([1,0,0],[0,2,0],1.7),([1,0],[-1,0],1.0)):
        p = HomogeneousPath.from_endpoints(x,y,horizon)
        flow = integrate_rk4(lambda t,f:p.control(t)@f,np.eye(len(x)),horizon,800)
        experiments.append({'model':'homogeneous_matrix','x':x,'y':y,'horizon':horizon,
                            'minimum_energy':p.energy,'antipodal_nonuniqueness':p.antipodal,
                            'flow_rk4':flow.tolist(),'flow_closed_form':p.flow(horizon).tolist(),
                            'flow_max_error':float(np.max(np.abs(flow-p.flow(horizon)))),
                            'endpoint_max_error':float(np.max(np.abs(flow@x-y))),
                            'shared_flow_determinant':float(np.linalg.det(flow))})
    inputs = np.array([-1,0,1,2],dtype=float)
    single = AffineScalarPath.from_endpoints(0,2)
    shared = AffineSharedPath.from_flow(1,2)
    outputs = integrate_rk4(lambda t,h:shared.control(t)[0]*h+shared.control(t)[1],inputs,1,800)
    single_m,single_c = single.flow(1)
    experiments.append({'model':'shared_scalar_affine','inputs':inputs.tolist(),
                        'requested_outputs':(inputs+2).tolist(),'outputs_rk4':outputs.tolist(),
                        'endpoint_max_error':float(np.max(np.abs(outputs-inputs-2))),
                        'minimum_energy':shared.energy,'distance':shared.distance,
                        'constant_translation_energy':2.0,
                        'single_pair_energy':single.energy,
                        'single_pair_same_control_outputs':(single_m*inputs+single_c).tolist(),
                        'single_pair_satisfies_shared_endpoints':False,
                        'shared_midpoint_flow':list(shared.flow(0.5))})
    # A time-varying homogeneous control reaches diag(-1,-2), which has no
    # real constant generator: any generator commutes with its exponential,
    # so distinct real eigenvalues would force a real diagonal generator.
    def matrix_control(t):
        c,s = math.cos(math.pi*t),math.sin(math.pi*t)
        r = np.array([[c,-s],[s,c]])
        return math.pi*np.array([[0,-1],[1,0]])+r@np.diag([0,math.log(2)])@r.T
    flow = integrate_rk4(lambda t,f:matrix_control(t)@f,np.eye(2),1,1200)
    experiments.append({'model':'shared_homogeneous_orientation_example',
                        'input_matrix':np.eye(2).tolist(),'target_matrix':[[-1,0],[0,-2]],
                        'flow_rk4':flow.tolist(),
                        'endpoint_max_error':float(np.max(np.abs(flow-np.diag([-1.,-2.])))),
                        'time_varying_energy':math.pi**2+math.log(2)**2/2,
                        'time_varying_energy_claimed_globally_optimal':False,
                        'real_constant_generator_exists':False})
    after = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    passed = result.wasSuccessful() and before==after and all(
        item['endpoint_max_error']<1e-8 for item in experiments)
    receipt = {'schema':'hepta.pft.endpoint-control-numerical-reference.v1',
               'python':sys.version,'numpy':np.__version__,'platform':platform.platform(),
               'source_sha256_before':before,'source_sha256_after':after,
               'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
               'test_seconds':test_seconds,'test_log_sha256':hashlib.sha256(log.getvalue().encode()).hexdigest(),
               'experiments':experiments,'passed':passed,
               'model_weight_recovery_claimed':False,'llm_forward_executed':False,
               'training_optimizer_used':False,'decentralized_speedup_measured':False,
               'scope':'Declared deterministic L2 control models; binary64 reference. '
                       'Closed-form global optimality is proved separately, not inferred from tests.'}
    (args.output/'ENDPOINT_CONTROL_RECEIPT.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'passed':passed,'tests_run':result.testsRun,'experiments':experiments},indent=2))
    return 0 if passed else 1


if __name__=='__main__':
    raise SystemExit(main())

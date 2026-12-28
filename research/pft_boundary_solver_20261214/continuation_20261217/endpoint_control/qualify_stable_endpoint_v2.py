"""Run the frozen v2 regression bundle and retain exact logs/source identities."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
import time
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'shared_affine'))
from fractions import Fraction


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git_blob_sha(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()


def snapshot(manifest):
    results = {}
    for record in manifest['sources']:
        relative = record['path']
        path = ROOT/relative
        if path.resolve().parent != ROOT and ROOT not in path.resolve().parents:
            raise ValueError('source escaped the frozen root')
        data = path.read_bytes()
        actual = git_blob_sha(data)
        if actual != record['git_blob']:
            raise ValueError('source pin mismatch: '+relative)
        results[relative] = {'git_blob':actual,'sha256':sha256(data),'bytes':len(data)}
    return results


def observe(label, thunk):
    try:
        return {'label':label,'status':'returned','value':thunk()}
    except Exception as exc:
        return {'label':label,'status':'raised','exception':type(exc).__name__,'message':str(exc)}


def boundaries():
    from endpoint_controls import AffineScalarPath, AffineSharedPath, HomogeneousPath
    from shared_affine_moments import EndpointMoments
    records = []
    for scale in (1e-4,1e-6,1e-8,1e-10):
        path = AffineSharedPath.from_flow(scale,0)
        records.append({'case':'observed_shared_pure_contraction','scale':scale,
                        'flow_at_end':path.flow(1),'control_at_end':path.control(1),
                        'energy':path.energy})
    for horizon in (1e-308,1e308):
        records.append({'case':'observed_energy_ordering','horizon':horizon,
                        'homogeneous_1_to_2':HomogeneousPath.from_endpoints([1.0],[2.0],horizon).energy,
                        'single_affine_0_to_1':AffineScalarPath.from_endpoints(0,1,horizon).energy,
                        'shared_scale_2':AffineSharedPath.from_flow(2,0,horizon).energy})
    path = AffineScalarPath.from_endpoints(1e200,-1e200)
    records.append({'case':'observed_intermediate_sinh_overflow',
                    'full_flow_at_end':path.flow(1),'full_flow_at_half':path.flow(0.5)})
    path = AffineSharedPath.from_flow(1,1e-200,1e-308)
    records.append({'case':'tiny_distance_tiny_horizon','distance':path.distance,
                    'theta0':path.theta0,'energy':path.energy,
                    'control_start':path.control(0),'control_end':path.control(path.horizon)})
    path = AffineSharedPath.from_flow(1e-10,2,1e308)
    records.append({'case':'normalized_huge_time','half_flow':path.flow(5e307),'energy':path.energy})
    for scale in (Fraction(1,10**400),Fraction(10**400)):
        records.append(observe('exact positive slope numerical range: '+str(scale),
                               lambda scale=scale:EndpointMoments.from_rows(
                                   'v2',[('a',0,0),('b',1,scale)]).solve()))
    records.append(observe('true energy overflow',
                           lambda:AffineSharedPath.from_flow(
                               2,0,float.fromhex('0x0.0000000000001p-1022')).energy))
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output',required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True,exist_ok=False)
    manifest_bytes = (ROOT/'SOURCE_MANIFEST.json').read_bytes()
    manifest = json.loads(manifest_bytes)
    before = snapshot(manifest)
    suite = unittest.defaultTestLoader.loadTestsFromNames([
        'test_endpoint_controls','test_shared_affine',
        'test_shared_affine_moments','test_stable_endpoint_boundaries',
    ])
    log = io.StringIO()
    start = time.perf_counter()
    result = unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    elapsed = time.perf_counter()-start
    log_bytes = log.getvalue().encode()
    (output/'test.log').write_bytes(log_bytes)
    boundary_error = None
    try:
        observations = boundaries()
    except Exception as exc:
        boundary_error = type(exc).__name__+': '+str(exc)
        observations = [{'boundary_collection_error':boundary_error}]
    boundary_bytes = (json.dumps(observations,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    (output/'BOUNDARY_RESULTS.json').write_bytes(boundary_bytes)
    after = snapshot(manifest)
    receipt = {
        'schema':'hepta.pft.endpoint-controls-stable-numerics.v2',
        'python':sys.version,'python_executable':sys.executable,
        'numpy':np.__version__,'platform':platform.platform(),
        'tests_run':result.testsRun,'failures':len(result.failures),
        'errors':len(result.errors),'skipped':len(result.skipped),
        'passed':result.wasSuccessful() and before==after and not result.skipped and boundary_error is None,
        'test_seconds':elapsed,'source_manifest_sha256':sha256(manifest_bytes),
        'source_before':before,'source_after':after,
        'test_log_sha256':sha256(log_bytes),
        'boundary_results_sha256':sha256(boundary_bytes),
        'boundary_collection_error':boundary_error,
        'scope':'Binary64 reference; preserved original tests plus targeted numerical regressions. Complete real arithmetic support is not claimed.',
        'v1_source_and_receipts_preserved':True,
        'new_llm_forward_executed':False,'native_crate_validation_claimed':False,
        'physical_nodes_training_measured':False,'historical_weights_recovered':False,
    }
    (output/'RECEIPT.json').write_text(json.dumps(receipt,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({'passed':receipt['passed'],'tests_run':result.testsRun,
                      'failures':len(result.failures),'errors':len(result.errors),
                      'test_seconds':elapsed,'output':str(output)},sort_keys=True))
    if not receipt['passed']:
        print(log.getvalue(),file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

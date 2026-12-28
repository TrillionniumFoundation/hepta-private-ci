"""Record a single-process exact shard-equivalence experiment, not a WAN run."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import unittest
from shared_affine_moments import EndpointMoments
from test_shared_affine_moments import fixture


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    root=Path(__file__).resolve().parent
    files=[root/name for name in ('shared_affine_moments.py','test_shared_affine_moments.py','qualify_shared_affine.py')]
    files.append(root.parent/'endpoint_controls.py')
    hashes={str(p.relative_to(root.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    log=io.StringIO()
    tests=unittest.defaultTestLoader.loadTestsFromName('test_shared_affine_moments')
    result=unittest.TextTestRunner(stream=log,verbosity=2).run(tests)
    rows=fixture()
    central=EndpointMoments.from_rows('fixed-coordinate-reference-v1',rows)
    shards=[EndpointMoments.from_rows(central.contract,rows[i::4]) for i in range(4)]
    solution=central.solve(1.7)
    after={str(p.relative_to(root.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    receipt={'schema':'hepta.pft.shared-affine-exact-moments-reference.v1',
             'source_sha256_before':hashes,'source_sha256_after':after,
             'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
             'passed':result.wasSuccessful() and hashes==after,
             'sample_count':central.n,'shard_sample_counts':[s.n for s in shards],
             'merge_orders_compared':24,'exact_parameter_grid_cases':25,
             'numeric_moments':[str(v) for v in central.numeric_moments()],
             'sample_ids':central.sample_ids,'source_moments_digest':central.digest(),
             'exact_scale':str(solution.exact_scale),'exact_shift':str(solution.exact_shift),
             'exact_residual_sum_squares':str(solution.exact_residual_sum_squares),
             'minimum_energy_binary64':solution.path.energy,
             'central_flow_endpoint':list(solution.path.flow(1.7)),
             'physical_nodes_executed':False,'new_llm_forward_executed':False,
             'all_row_moments_from_explicit_reference_rows':True,
             'same_quality_training_speedup_measured':False,
             'communication_scope':'Five additive rational moments and count; full sample IDs and contract metadata also required. No network bytes or bit-complexity bound measured.'}
    (args.output/'tests.txt').write_text(log.getvalue())
    (args.output/'SHARED_AFFINE_MOMENTS_RECEIPT.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in receipt.items() if k not in ('sample_ids','source_sha256_before','source_sha256_after')},indent=2))
    return 0 if receipt['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())

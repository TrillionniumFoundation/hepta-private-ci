"""First frozen-source synthetic qualification; no benchmark or old study is loaded."""
import argparse
import json
from pathlib import Path
import time
from fee_dependencies import base, environment, prior_io, sha, source_identity, write_json
import fee_qualification_contracts
import fee_qualification_execution
import fee_qualification_math
import fee_qualification_pipeline


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--teacher', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    execution_environment = environment('local_cpu_fallback_v1')
    identity = source_identity()
    if sha(args.teacher) != base.fixture.TEACHER_SHA:
        raise ValueError('The qualification teacher differs from its fixed main artifact')
    args.out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    binding = {'synthetic_only': True, 'source_identity': identity}
    checks = {'fees_and_exact_local_ties': fee_qualification_math.examples(),
              'variable_depth_fee_location': fee_qualification_math.depth_accounting(),
              'physical_routes_and_budget': fee_qualification_execution.check(args.teacher, args.out),
              'contracts_and_before_physics_rejections': fee_qualification_contracts.check(args.teacher, args.out, binding),
              'synthetic_pipeline': fee_qualification_pipeline.check(args.teacher, args.out, identity)}
    if source_identity() != identity:
        raise ValueError('Qualification source changed during execution')
    result = {'schema': 'hepta.fee-aware-tree.qualification.v1', 'passed': True,
              'source_identity': identity, 'execution_environment': execution_environment,
              'teacher_sha256': base.fixture.TEACHER_SHA, 'teacher_bytes': args.teacher.stat().st_size,
              'checks': checks, 'real_dataset_reads': 0, 'prior_real_bank_reads': 0,
              'benchmark_forward_examples': 0, 'real_candidate_selection': False,
              'generator_parameter_updates': 0, 'synthetic_tree_fits': 8,
              'population_improvement_proven': False, 'elapsed_seconds': time.perf_counter()-started}
    write_json(args.out/'qualification.json', result)
    manifest = prior_io.archive_manifest(args.out)
    print(json.dumps({'passed': True, 'file_manifest_sha256': manifest,
                      'elapsed_seconds': result['elapsed_seconds']}))


if __name__ == '__main__':
    main()

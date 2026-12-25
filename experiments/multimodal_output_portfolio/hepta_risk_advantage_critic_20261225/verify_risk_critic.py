"""First complete synthetic qualification of the frozen risk-advantage study."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import platform
import time
import critic_io as io
import critic_qualification_contracts
import critic_qualification_execution
import critic_qualification_math
import critic_qualification_pipeline
from frozen_dependencies import source_identity


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--teacher', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    environment = {'python': platform.python_version(),
                   **{n: importlib.metadata.version(n) for n in ('numpy', 'pillow')}}
    if environment != {'python': '3.12.16', 'numpy': '2.3.5', 'pillow': '13.0.0'}:
        raise ValueError('Prospectively declared qualification environment differs')
    started = time.perf_counter()
    identity = source_identity()
    args.out.mkdir(parents=True, exist_ok=False)
    binding = {'synthetic_qualification_only': True, 'source_identity': identity}
    checks = {'complete_law': critic_qualification_math.complete_law_checks(),
              'ridge': critic_qualification_math.ridge_checks(),
              'risk_mean_opposite_order': critic_qualification_math.opposite_order(),
              'finite_regret': critic_qualification_math.regret_checks(),
              'physical': critic_qualification_execution.physical_checks(args.teacher, args.out),
              'contracts': critic_qualification_contracts.check(args.teacher, args.out, binding),
              'complete_synthetic_pipeline': critic_qualification_pipeline.check(args.teacher, args.out, binding)}
    if source_identity() != identity:
        raise ValueError('Source changed during qualification')
    result = {'schema': 'hepta.risk-advantage.qualification.v1', 'passed': True,
              'source_identity': identity, 'environment': environment, 'checks': checks,
              'real_dataset_reads': 0, 'benchmark_forward_examples': 0,
              'generator_parameter_updates': 0, 'real_candidate_selection': False,
              'synthetic_linear_fits': 6,
              'population_calibration_proven': False,
              'elapsed_seconds': time.perf_counter()-started}
    io.write_json(args.out/'qualification.json', result)
    manifest = io.archive_manifest(args.out)
    print(json.dumps({'passed': True, 'file_manifest_sha256': manifest,
                      'elapsed_seconds': result['elapsed_seconds']}))


if __name__ == '__main__':
    main()

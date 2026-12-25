"""Run each predeclared seed once after complete source publication and qualification."""
import argparse
import json
from pathlib import Path
from fee_dependencies import (ENVIRONMENTS, HERE, environment, prior_io, qualification,
                              sha, source_identity, write_json)
from fee_originals import admit_prior
from fee_study import execute


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', type=int, choices=(17, 71), required=True)
    parser.add_argument('--prior-study', type=Path, required=True)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--generator', type=Path, required=True)
    parser.add_argument('--qualification', type=Path, required=True)
    parser.add_argument('--qualification-sha256', required=True)
    parser.add_argument('--runtime-profile', choices=tuple(ENVIRONMENTS), default='colab_cpu_v1')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    execution_environment = environment(args.runtime_profile)
    qualification_sha = qualification(args.qualification, args.qualification_sha256)
    prior = admit_prior(args.prior_study, args.seed)
    old_identity = prior['run_identity']
    identity = {'profile': 'hepta.fee-aware-tree.v1', 'seed': args.seed,
                'source_identity': source_identity(), 'protocol_sha256': sha(HERE/'PROTOCOL.json'),
                'generator_sha256': old_identity['generator_sha256'],
                'inputs_sha256': old_identity['inputs_sha256'],
                'prior_bank_sha256': prior['pin']['bank_sha256'],
                'prior_result_sha256': prior['pin']['result_sha256'],
                'prior_file_manifest_sha256': prior['pin']['file_manifest_sha256'],
                'execution_environment': execution_environment}
    parameters, mean, lineage = prior_io.generator(args.generator, args.seed)
    args.out.mkdir(parents=True, exist_ok=False)
    write_json(args.out/'ADMISSION.json', {'run_identity': identity,
               'qualification_sha256': qualification_sha, 'generator_lineage': lineage,
               'all_prior_artifacts_opaque_hash_verified': len(prior['records']),
               'private_media_inputs': False})
    cohort = prior_io.load_split(args.inputs, 'critic')
    result = execute(parameters, mean, cohort, prior, identity, args.out, args.inputs, args.generator)
    manifest = prior_io.archive_manifest(args.out)
    print(json.dumps({'status': 'completed', 'seed': args.seed, 'file_manifest_sha256': manifest,
                      'selected': result['selected_on_calibration'],
                      'selected_validation_ce': result['selected_validation']['metrics']['root_ce_eta4']}))


if __name__ == '__main__':
    main()

"""First explicit finite qualification; complete source admission precedes imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import time
import traceback

HERE = Path(__file__).resolve().parent
ENVIRONMENTS = {'local_cpu_reference_v1': '3.12.16', 'cloud_cpu_reference_v1': '3.13.18'}


def source_identity(expected):
    raw = (HERE/'SOURCE_MANIFEST.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('The complete published source manifest differs')
    rows = json.loads(raw)['files']
    for name, record in rows.items():
        member = HERE/name
        if (Path(name).is_absolute() or '..' in Path(name).parts or member.is_symlink()
                or not member.resolve().is_relative_to(HERE)):
            raise ValueError('Unsafe source member')
        data = member.read_bytes()
        if {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()} != record:
            raise ValueError('Source member changed before scientific import: '+name)
    return rows


def main(args):
    source_identity(args.source_manifest_sha256)
    if (not re.fullmatch('[0-9a-f]{40}', args.source_commit)
            or platform.python_version() != ENVIRONMENTS[args.runtime_profile]
            or os.environ.get('PYTHONDONTWRITEBYTECODE') != '1'):
        raise ValueError('Published commit, exact admitted Python and no-bytecode mode are required')
    for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        if os.environ.get(key) != '1':
            raise ValueError('All four numerical thread variables must equal one')
    args.output.mkdir(parents=True, exist_ok=False)
    result = {'schema': 'hepta.fixed-law-vector.qualification.v1', 'status': 'running',
              'source_manifest_sha256': args.source_manifest_sha256,
              'source_commit': args.source_commit, 'runtime_profile': args.runtime_profile,
              'python': platform.python_version(), 'implementation': platform.python_implementation(),
              'private_inputs': 0, 'model_training': 0, 'old_tests_or_qualifications_repeated': 0}
    started = time.perf_counter()
    try:
        from vector_recording import write
        write(args.output/'PREIMPORT_ADMISSION.json', result)
        from qualification_cases import fixtures, semantic_fixtures
        from qualification_reference import run_all
        from qualification_semantics import run as semantics
        from qualification_refusals import run as refusals
        cases = fixtures()+semantic_fixtures()
        owners, comparisons = run_all(args.output, cases)
        semantic_root, refusal_root = args.output/'semantics', args.output/'refusals'
        semantic_root.mkdir()
        refusal_root.mkdir()
        semantic_result = semantics(semantic_root, owners)
        refusal_result = refusals(refusal_root, cases, owners)
        total_roots = sum(row['root_policies'] for row in comparisons)
        total_records = sum(row['all_records'] for row in comparisons)
        if len(cases) != 14 or total_roots != 148 or total_records != 248:
            raise AssertionError('The predeclared finite fixture class changed')
        source_identity(args.source_manifest_sha256)
        result.update(status='passed', cases=comparisons, semantics=semantic_result,
                      refusals=refusal_result, complete_fixture_models=len(cases),
                      root_witnesses=total_roots, total_frontier_records=total_records,
                      max_scaled_ndu_error=max(row['maximum_scaled_ndu_error'] for row in comparisons),
                      exact_fraction_risk_and_work=True,
                      ndu_scope='frozen F64 kernel and finite deterministic public policies, not exact-real optimum')
    except Exception as error:
        result.update(status='failed', error=repr(error), traceback=traceback.format_exc())
    finally:
        result['wall_seconds'] = time.perf_counter()-started
        (args.output/'RESULT.json').write_text(json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+'\n')
        from vector_recording import file_manifest
        (args.output/'FILE_MANIFEST.json').write_text(json.dumps({'files': file_manifest(args.output)},
                                                               sort_keys=True, indent=2)+'\n')
    print(json.dumps({k: v for k, v in result.items() if k not in ('cases', 'traceback')}, sort_keys=True))
    if result['status'] != 'passed':
        raise SystemExit(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-manifest-sha256', required=True)
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--runtime-profile', choices=tuple(ENVIRONMENTS), required=True)
    parser.add_argument('--output', type=Path, required=True)
    main(parser.parse_args())

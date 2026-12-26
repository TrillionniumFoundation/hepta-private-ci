"""One frozen finite qualification; preserve every produced success/failure file."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback
import qualification_contracts
import qualification_directions
import qualification_rare
from qualification_support import fixture, public_snapshot

HERE = Path(__file__).resolve().parent


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+'\n')


def identity():
    manifest = HERE/'SOURCE_MANIFEST.json'
    data = json.loads(manifest.read_text())
    for name, record in data['files'].items():
        path = HERE/name
        if (Path(name).is_absolute() or '..' in Path(name).parts or path.is_symlink()
                or not path.resolve().is_relative_to(HERE) or path.stat().st_size != record['bytes']
                or hashlib.sha256(path.read_bytes()).hexdigest() != record['sha256']):
            raise ValueError('The complete frozen source bytes differ: '+name)
    return {'source_manifest_sha256': hashlib.sha256(manifest.read_bytes()).hexdigest(),
            'source_file_count': len(data['files'])}


def file_manifest(folder):
    records = {}
    for path in sorted(folder.rglob('*')):
        if path.is_file() and path.name != 'FILE_MANIFEST.json':
            data = path.read_bytes()
            records[path.relative_to(folder).as_posix()] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    write(folder/'FILE_MANIFEST.json', {'files': records})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    before = identity()
    args.out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    write(args.out/'ADMISSION.json', {'source_identity': before,
        'started_at_utc': datetime.now(timezone.utc).isoformat(),
        'python': platform.python_version(), 'platform': platform.platform(),
        'implementation': sys.implementation.name, 'dependencies': 'Python standard library only',
        'benchmark_rows': 0, 'physical_hcsn_or_media_executed': False})
    write(args.out/'FIXTURE.json', public_snapshot(fixture()))
    journal = args.out/'NUMERICAL_PREFIX.jsonl'
    def emit(section, row):
        with journal.open('a') as stream:
            stream.write(json.dumps({'section': section, 'comparison': row}, allow_nan=False)+'\n')
    try:
        directions = qualification_directions.run(lambda row: emit('ordinary', row))
        write(args.out/'DIRECTIONS.json', directions)
        rare = qualification_rare.run(lambda row: emit('rare', row))
        write(args.out/'RARE.json', rare)
        refused = qualification_contracts.refusals()
        write(args.out/'REFUSALS.json', refused)
        omissions = qualification_contracts.omitted_chains(lambda row: emit('omission', row))
        write(args.out/'OMISSIONS.json', omissions)
        semantics = qualification_contracts.semantic_checks()
        write(args.out/'SEMANTICS.json', semantics)
        if identity() != before:
            raise ValueError('Source bytes changed during the first qualification')
        result = {'schema': 'hepta.joint-bayes-weighted.qualification.v1', 'passed': True,
            'source_identity': before, 'ordinary_directions': 50, 'ordinary_difference_comparisons': 100,
            'rare_difference_comparisons': 32, 'contract_refusals': 32, 'before_terminal_refusals': 25,
            'omitted_chain_negative_controls': 2, 'dominant_center_negative_controls': 1,
            'maximum_ordinary_scaled_error': directions['maximum_scaled_error'],
            'benchmark_rows': 0, 'learned_posterior_claim': False, 'full_qvi_or_actor_training_claim': False,
            'directed_rounding_certificate': False, 'wall_seconds': time.perf_counter()-started}
        write(args.out/'qualification.json', result)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    except BaseException as error:
        write(args.out/'FAILURE.json', {'error_type': type(error).__name__, 'message': str(error),
              'traceback': traceback.format_exc(), 'wall_seconds': time.perf_counter()-started,
              'source_identity': before, 'scientific_retry_performed': False})
        raise
    finally:
        file_manifest(args.out)


if __name__ == '__main__':
    main()

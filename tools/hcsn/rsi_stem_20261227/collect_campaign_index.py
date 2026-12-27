"""Collect completed campaign evidence without publishing example-level records."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path


def identify_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        before = path.stat()
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(block)
        after = path.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (
        after.st_ino, after.st_size, after.st_mtime_ns
    ):
        raise RuntimeError('artifact changed while hashing: ' + str(path))
    return dict(path=str(path), bytes=after.st_size, sha256=digest.hexdigest())


def collect_run(directory):
    with (directory / 'campaign.lock').open() as lock:
        fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        report_path = directory / 'report.json'
        raw = report_path.read_bytes()
        report = json.loads(raw)
        if report['status'] != 'completed':
            raise ValueError('campaign report is not completed')
        checkpoint_path = Path(report['checkpoint']['path'])
        if checkpoint_path.resolve() != (directory / 'last.pt').resolve():
            raise ValueError('checkpoint is not owned by this run directory')
        actual = identify_file(checkpoint_path)
        if any(actual[k] != report['checkpoint'][k] for k in ('bytes', 'sha256')):
            raise ValueError('report does not identify the current checkpoint')
        changes = report['net_parameter_changes']
        row = dict(
            run=directory.name, scale=report['scale'], status=report['status'],
            actual_parameters=report['actual_parameters'], target_scale=report['target_scale'],
            config=report['config'], source_hashes=report['source_hashes'],
            training=report['training'], checkpoint=actual,
            net_changed_elements=changes['changed_elements'],
            net_changed_fraction=changes['changed_elements'] / report['actual_parameters'],
            net_groups=changes['groups'], development=report['development'],
            test_history=report['test_history'], peak=report['peak_device_memory'],
            invocation_wall_seconds=report['invocation_wall_seconds'],
            report_sha256=hashlib.sha256(raw).hexdigest(), claims=report['claims'],
        )
        if (directory / 'best.pt').is_file():
            row['best_checkpoint'] = dict(
                **identify_file(directory / 'best.pt'),
                development_selected_step=report['development']['best_step'],
                selection_metric='weighted_training_style_objective on retrospective development',
            )
        return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs-root', required=True, type=Path)
    parser.add_argument('--run', action='append', required=True)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    rows = []
    for name in args.run:
        if Path(name).name != name or name in ('.', '..'):
            raise ValueError('run names must be single path components')
        rows.append(collect_run(args.runs_root / name))
    result = dict(schema='hepta.hcsn.completed-campaign-index.v2', rows=rows,
                  scientific_scope='retrospective domain training; not general foundation qualification',
                  includes_private_training_examples=False)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + '.tmp')
    temporary.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    temporary.replace(args.output)
    print(json.dumps(dict(path=str(args.output), runs=len(rows),
                          steps={r['run']: r['training']['attempted_steps'] for r in rows})))


if __name__ == '__main__':
    main()

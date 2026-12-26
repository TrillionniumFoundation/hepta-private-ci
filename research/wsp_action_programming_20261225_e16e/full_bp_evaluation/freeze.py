import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path


def identity(payload):
    return dict(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())


def save(path, value):
    payload = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(payload)
    return identity(payload)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fresh-run', type=Path, required=True)
    parser.add_argument('--development-run', type=Path, required=True)
    parser.add_argument('--code', type=Path, required=True)
    options = parser.parse_args()
    root = Path(__file__).resolve().parent
    release = json.loads((root / 'ACCESS_RELEASE.json').read_bytes())
    for filename, expected in release['pins'].items():
        assert identity((root.parent / filename).read_bytes()) == expected
    assert release['parameter_freeze_validated'] and not release['candidate_reselection_permitted']
    external = dict(reference_data=options.code / 'ndu_ray_search/reference_data.py',
        primary_protocol=options.code / 'fresh_evaluation_v2/PROTOCOL.json',
        original_fresh_worlds=options.code / 'fresh_evaluation/worlds.py',
        statistics=options.code / 'fresh_evaluation/statistics.py',
        development_protocol=options.code / 'budget_bias_validation/PROTOCOL.json',
        development_evaluation=options.code / 'budget_bias_validation/evaluation.py',
        moments=root.parent / 'structural_methods/fresh_secondary_bounds.py')
    descriptor = dict(fresh_run=str(options.fresh_run.resolve()), development_run=str(options.development_run.resolve()),
                      external={name: str(path.resolve()) for name, path in external.items()})
    descriptor_pin = save(root / 'INPUTS.private.json', descriptor)
    names = ('PROTOCOL.json', 'ACCESS_RELEASE.json', 'IMPLEMENTATION.json', 'common.py', 'freeze.py', 'evaluate.py', 'analysis.py', 'run.py')
    frozen = dict(schema='hepta.wsp.full-bp-evaluation-source-freeze.v1', frozen_at_UTC=datetime.now(timezone.utc).isoformat(),
        sources={name: identity((root / name).read_bytes()) for name in names}, input_descriptor=descriptor_pin,
        external={name: identity(path.read_bytes()) for name, path in external.items()},
        candidate=release['pins']['full_bp_baseline/run1/PARAMETERS_FROZEN.json'],
        fresh2_outcomes_read_at_freeze=False, no_training=True, no_new_worlds=True)
    print(json.dumps(dict(completed=True, source_freeze=save(root / 'SOURCE_FREEZE.json', frozen)), sort_keys=True))


if __name__ == '__main__':
    main()

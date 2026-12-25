import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time


def pin(payload):
    return dict(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())


def save(path, value):
    payload = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(payload)
    return pin(payload)


def main():
    started = time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--action', type=Path, required=True)
    parser.add_argument('--materials', type=Path, required=True)
    parser.add_argument('--constraints', type=Path, required=True)
    options = parser.parse_args()
    root = Path(__file__).resolve().parent
    reference, action, materials = options.reference.resolve(), options.action.resolve(), options.materials.resolve()
    scientific = json.loads((reference / 'PROTOCOL.json').read_bytes())
    original_action = json.loads((action / 'PROTOCOL.json').read_bytes())
    protocol = json.loads((root / 'PROTOCOL.json').read_bytes())
    assert protocol['radius'] == scientific['fit']['radius'] == original_action['radius']
    assert protocol['adam'] == original_action['adam'] and protocol['margin'] == original_action['fit_margin']
    paths = dict(scientific_protocol=reference / 'PROTOCOL.json', evaluation_protocol=reference / 'EVALUATION_PROTOCOL.json',
                 teacher_preparation=reference / 'PREPARATION_RESULT.json', dataset=Path(scientific['dataset_root']) / 'DATASET.json',
                 e6=reference.parent / 'inputs/e6.json.gz', action_protocol=action / 'PROTOCOL.json',
                 build_constraints=action / 'build_constraints.py', affine_fit_source=action / 'fit_actions.py',
                 constraints=options.constraints.resolve(), interface=materials / 'fresh_interfaces_4304.py',
                 source_identity=materials / 'source_closure/SOURCE_IDENTITY.json',
                 value_core=Path(scientific['original_value_core']['file']), io_tools=reference.parent / 'io_tools.py')
    files = {name: dict(path=str(path), pin=pin(path.read_bytes())) for name, path in paths.items()}
    expected = dict(scientific_protocol='d4614bd44dfef980d168f26dac99e2c5ce0b63cf0618ff9917ff99ce12e20cbe',
                    action_protocol='7f6311d1d98c78f753457087816466e59758607aaaa2ee23e270d199d452d676',
                    e6='da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d',
                    constraints='e35535731d396b11608fb14944655caf8bb1dbcb711aef035793d62b022c0c2a',
                    interface='baa1448886666163e534eaf88c0a460ddd2740b47a0b5f9087fb48c168b30ffd',
                    source_identity='513a41c9cf3066b22eefa288cb7a5c787d9f8e5fa7f8aa63e7c343c7dbc0f643')
    assert all(files[name]['pin']['sha256'] == digest for name, digest in expected.items())
    assert files['dataset']['pin'] == scientific['dataset']
    evaluation = json.loads(paths['evaluation_protocol'].read_bytes())
    assert files['teacher_preparation']['pin'] == evaluation['preparation']
    manifest = dict(roots=dict(reference=str(reference), action=str(action), materials=str(materials)), files=files)
    manifest_pin = save(root / 'INPUTS.private.json', manifest)
    source_names = ('core.py', 'prepare.py', 'freeze.py', 'run.py', 'PROTOCOL.json')
    frozen = dict(schema='hepta.wsp.full-bp-source-freeze.v1', frozen_at_UTC=datetime.now(timezone.utc).isoformat(),
                  fitting_started=False, source_pins={name: pin((root / name).read_bytes()) for name in source_names},
                  input_manifest=manifest_pin, external_pins={name: entry['pin'] for name, entry in files.items()},
                  freeze_CPU_seconds=time.process_time() - started)
    print(json.dumps(dict(source_freeze=save(root / 'SOURCE_FREEZE.json', frozen), completed=True), sort_keys=True))


if __name__ == '__main__':
    main()

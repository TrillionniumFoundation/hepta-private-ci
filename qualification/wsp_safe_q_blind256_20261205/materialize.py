"""Create a separate byte-checked local evidence/model directory; no forward or fit."""
from pathlib import Path
import argparse
import gzip
import hashlib
import importlib.util
import json
from reconstruct_evidence import reconstruct


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    here = Path(__file__).parent
    args.output.mkdir(exist_ok=False)
    restored = reconstruct(here / 'semantic_records', args.output / 'evidence')
    models = args.output / 'models'
    models.mkdir()
    pins = {'TRAINED_MODEL.json': '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937',
            'ENVIRONMENT_REFERENCE.json': '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'}
    for name, expected in pins.items():
        b = gzip.decompress((here / 'models' / (name + '.gz')).read_bytes())
        assert sha(b) == expected
        with (models / name).open('xb') as f:
            f.write(b)
    spec = importlib.util.spec_from_file_location('frozen_reconstructor', here / 'models/reconstruct_patch.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    original = (models / 'TRAINED_MODEL.json').read_bytes()
    reconstructed = {}
    for label in ('safe_q79', 'fista', 'adam'):
        patch = json.loads((here / 'models' / (label + '_EXACT_PATCH.json')).read_bytes())
        b = module.reconstruct(original, patch)
        with (models / (label + '.json')).open('xb') as f:
            f.write(b)
        reconstructed[label] = {'sha256': sha(b), 'bytes': len(b), 'changed_words': patch['changed_words']}
    print(json.dumps({'status': 'MATERIALIZED_BYTE_EXACT', 'models': reconstructed, 'evidence': restored,
                      'model_calls': 0, 'optimizer_calls': 0, 'input_modified': False}, indent=2))


if __name__ == '__main__':
    main()

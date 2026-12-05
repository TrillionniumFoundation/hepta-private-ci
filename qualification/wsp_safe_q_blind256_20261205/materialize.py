"""Create a separate byte-checked local evidence/model directory; no forward or fit."""
from pathlib import Path
import argparse
import gzip
import hashlib
import importlib.util
import json
import zipfile


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    here = Path(__file__).parent
    raw = (here / 'COMPACT_EVIDENCE.zip').read_bytes()
    assert len(raw) == 1834342 and sha(raw) == 'a23c68ebf30bf04e72150cd0e59e30043432d3b7e8229b6944d5f1b98ba1dcd1'
    args.output.mkdir(exist_ok=False)
    with zipfile.ZipFile(here / 'COMPACT_EVIDENCE.zip') as z:
        assert len(z.infolist()) == 23 and sum(i.file_size for i in z.infolist()) == 7576785
        for info in z.infolist():
            rel = Path(info.filename)
            assert not rel.is_absolute() and '..' not in rel.parts
            target = args.output / 'evidence' / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as f:
                f.write(z.read(info))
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
    print(json.dumps({'status': 'MATERIALIZED_BYTE_EXACT', 'models': reconstructed,
                      'model_calls': 0, 'optimizer_calls': 0, 'input_modified': False}, indent=2))


if __name__ == '__main__':
    main()

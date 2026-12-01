"""Rerun only the frozen independent verifier against original retained artifacts."""
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import traceback
import zipfile


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def extract(raw, destination):
    destination.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        assert archive.testzip() is None
        for item in archive.infolist():
            path = Path(item.filename)
            assert not path.is_absolute() and '..' not in path.parts and not item.is_dir()
        archive.extractall(destination)


def main(context):
    root = Path.cwd(); summary = root/'summary'; summary.mkdir(exist_ok=False)
    status = {'schema': 'hepta-original-Colab-readback-only-v1', 'new_worlds': 0,
        'new_native_program_runs': 0, 'same_frozen_verifier': True, 'tolerance_changes': 0,
        'prior_H_bitwise_failure_preserved': True, 'complete': False}
    try:
        chunks = []
        for item in context['input_parts']['parts']:
            raw = Path(item['remote_path']).read_bytes()
            assert len(raw) == item['bytes'] and digest(raw) == item['sha256']
            chunks.append(raw)
        raw = b''.join(chunks)
        assert digest(raw) == context['input_sha256'] == '8f08d17f9262fc5036a177cbb5c2b1a5b8fecc6970e7e08db79a4ec5e3c8d967'
        extract(raw, root/'input')
        for batch, entry in enumerate(context['batches']):
            assert entry['batch'] == batch
            pieces = []
            for item in entry['parts']:
                part = Path(item['remote_path']).read_bytes()
                assert len(part) == item['size'] and digest(part) == item['sha256']
                pieces.append(part)
            payload = b''.join(pieces)
            assert digest(payload) == entry['raw_zip_sha256'] and len(payload) == entry['raw_zip_bytes']
            extract(payload, root/'batches'/f'batch_{batch:02}')
        source = root/'input/source/wsp_analytic_belief_cloud_confirm_20261201'
        assert digest((source/'aggregate.py').read_bytes()) == '89f04b59bd400d72988131f6eed32ced3b5c78b41cc6821135bc93534fad4049'
        sys.path.insert(0, str(source))
        from aggregate import run
        run(root/'input', root/'batches', root/'aggregate')
        result = json.loads((root/'aggregate/INDEPENDENT_READBACK.json').read_text())
        assert result['status'] == 'COMPLETE_INDEPENDENT_SOURCE_AND_EXACT_READBACK' and result['worlds'] == 512
        status.update(complete=True, independent_readback=result)
    except BaseException:
        (summary/'FAILURE.txt').write_text(traceback.format_exc())
    finally:
        for name in ('RESULT.json', 'INDEPENDENT_READBACK.json', 'COMPLETE_MEMBER_PINS.json', 'OBSERVATIONS.jsonl'):
            path = root/'aggregate'/name
            if path.exists(): (summary/name).write_bytes(path.read_bytes())
        (summary/'STATUS.json').write_text(json.dumps(status, indent=2)+'\n')
        (summary/'CONTEXT.private.json').write_text(json.dumps(context, indent=2)+'\n')
        with zipfile.ZipFile(root/'READBACK_SUMMARY.zip', 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in sorted(summary.iterdir()): archive.write(path, path.name)
        print(json.dumps(status), flush=True)


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    os.umask(0o077)
    main(POST_CONTEXT)

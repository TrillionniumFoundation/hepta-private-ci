"""Provider-only transport around the byte-frozen cloud confirmation controller."""
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import traceback
import zipfile

INPUT = Path('/content/hepta_neuron3fa_confirmb_8f08d17f9262fc50.inputs.zip')
INPUT_SHA = '8f08d17f9262fc5036a177cbb5c2b1a5b8fecc6970e7e08db79a4ec5e3c8d967'
PART_SIZE = 16*1024*1024
PARTS = 8


class SplitWriter(io.RawIOBase):
    def __init__(self, output):
        self.output = output
        self.position = 0
        self.digest = hashlib.sha256()
        self.handle = None
        self.part = -1

    def writable(self):
        return True

    def seekable(self):
        return False

    def tell(self):
        return self.position

    def write(self, data):
        total = len(data)
        view = memoryview(data)
        while view:
            part = self.position//PART_SIZE
            if part >= PARTS:
                raise ValueError('frozen transport archive capacity exceeded')
            if part != self.part:
                if self.handle is not None:
                    self.handle.flush()
                    os.fsync(self.handle.fileno())
                    self.handle.close()
                self.handle = (self.output/f'part_{part:02}.bin').open('wb')
                self.part = part
            size = min(len(view), PART_SIZE-self.position % PART_SIZE)
            chunk = view[:size]
            self.handle.write(chunk)
            self.digest.update(chunk)
            self.position += size
            view = view[size:]
        return total

    def finish(self):
        if self.handle is not None:
            self.handle.flush()
            os.fsync(self.handle.fileno())
            self.handle.close()
            self.handle = None


def run(batch):
    sys.dont_write_bytecode = True
    assert 0 <= batch < 8
    output = Path.cwd()
    for part in range(PARTS):
        (output/f'part_{part:02}.bin').write_bytes(b'')
    receipt = {'schema': 'hepta-colab-frozen-batch-transport-v1', 'batch': batch,
               'scientific_request_id': f'neuron3fa20261201b{batch:02}',
               'execution_key': f'neuron3fa-confirmb-colab-b{batch:02}', 'input_sha256': INPUT_SHA}
    evidence = output/'evidence'
    try:
        raw = INPUT.read_bytes()
        assert len(raw) == 2677399 and hashlib.sha256(raw).hexdigest() == INPUT_SHA
        with tempfile.TemporaryDirectory(prefix='hepta-neuron-frozen-') as temporary:
            root = Path(temporary)
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                for info in archive.infolist():
                    name = Path(info.filename)
                    assert not name.is_absolute() and '..' not in name.parts
                    assert info.file_size < 32*1024*1024
                archive.extractall(root)
            sys.path.insert(0, str(root/'source/wsp_analytic_belief_cloud_confirm_20261201'))
            from run_batch import provider_main
            provider_main(root, batch, evidence, receipt['scientific_request_id'])
            receipt['scientific_success'] = not (evidence/'FAILURE.json').exists()
    except BaseException:
        evidence.mkdir(exist_ok=True)
        (evidence/'TRANSPORT_FAILURE.json').write_text(json.dumps({'error': traceback.format_exc()}, indent=2)+'\n')
        receipt['scientific_success'] = False
    finally:
        writer = SplitWriter(output)
        try:
            with zipfile.ZipFile(writer, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
                for path in sorted(evidence.rglob('*')):
                    if path.is_file():
                        archive.write(path, path.relative_to(evidence).as_posix())
        finally:
            writer.finish()
        receipt['archive_bytes'] = writer.position
        receipt['archive_sha256'] = writer.digest.hexdigest()
        receipt['parts'] = []
        for part in range(PARTS):
            path = output/f'part_{part:02}.bin'
            raw = path.read_bytes()
            receipt['parts'].append({'path': path.name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        (output/'BATCH_TRANSPORT.json').write_text(json.dumps(receipt, indent=2)+'\n')
        print(json.dumps(receipt), flush=True)


if __name__ == '__main__':
    run(BATCH_INDEX)

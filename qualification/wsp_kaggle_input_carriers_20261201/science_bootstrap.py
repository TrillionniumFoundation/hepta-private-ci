"""Load SHA-bound private carrier artifacts and run the unchanged scientific batch."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile

WHOLE_SHA = '8f08d17f9262fc5036a177cbb5c2b1a5b8fecc6970e7e08db79a4ec5e3c8d967'


def main(batch, carrier_pins):
    assert 0 <= batch < 8 and len(carrier_pins) == 2
    sys.dont_write_bytecode = True
    pieces = []
    for i, pin in enumerate(carrier_pins):
        name = f'hepta_frozen_neuron3fa_input_part_{i:02}.bin'
        matches = list(Path('/kaggle/input').rglob(name))
        assert len(matches) == 1 and matches[0].is_file()
        raw = matches[0].read_bytes()
        assert len(raw) == pin['part_bytes'] and hashlib.sha256(raw).hexdigest() == pin['part_sha256']
        pieces.append(raw)
    raw = b''.join(pieces)
    assert len(raw) == 2677399 and hashlib.sha256(raw).hexdigest() == WHOLE_SHA
    destination = Path('/kaggle/working/hepta_evidence')
    with tempfile.TemporaryDirectory(prefix='hepta-neuron-frozen-') as temporary:
        root = Path(temporary)
        with zipfile.ZipFile(BytesIO(raw)) as archive:
            for info in archive.infolist():
                name = Path(info.filename)
                assert not name.is_absolute() and '..' not in name.parts and info.file_size < 32*1024*1024
            archive.extractall(root)
        sys.path.insert(0, str(root/'source/wsp_analytic_belief_cloud_confirm_20261201'))
        from run_batch import provider_main
        provider_main(root, batch, destination, f'neuron3fa20261201b{batch:02}')
    for path in destination.iterdir():
        shutil.move(str(path), '/kaggle/working/'+path.name)
    destination.rmdir()


if __name__ == '__main__':
    main(BATCH_INDEX, CARRIER_PINS)

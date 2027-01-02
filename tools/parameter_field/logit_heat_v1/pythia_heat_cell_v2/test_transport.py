"""Only synthetic 16-piece transport; no scientific invocation."""
from pathlib import Path
import hashlib
import json
import random
import tarfile
import tempfile
import time
from cloud_private_split_entry import archive_paths


def main():
    root = Path(__file__).resolve().parent
    wall = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="transport_only_", dir=root) as name:
        temp = Path(name)
        source = temp/"synthetic";source.mkdir()
        out = temp/"out";out.mkdir()
        rng = random.Random(20270102)
        expected = {}
        for i in range(15):
            path = source/("part_%02d.bin" % i)
            data = rng.randbytes(3*1024*1024)
            path.write_bytes(data)
            expected["synthetic/"+path.name] = hashlib.sha256(data).hexdigest()
        receipt = archive_paths(out,[source])
        assert receipt['archive_complete'] and len(receipt['parts']) == 16, receipt
        digest = hashlib.sha256()
        combined = temp/'combined.tar.gz'
        with combined.open('xb') as stream:
            for item in receipt['parts']:
                data = (out/item['file']).read_bytes()
                assert len(data) == item['bytes'] <= 3*1024*1024
                assert hashlib.sha256(data).hexdigest() == item['sha256']
                digest.update(data);stream.write(data)
        assert digest.hexdigest() == receipt['concatenated_sha256']
        with tarfile.open(combined,'r:gz') as archive:
            actual = {x.name:hashlib.sha256(archive.extractfile(x).read()).hexdigest() for x in archive if x.isfile()}
        assert actual == expected
    result = {'schema':'hepta.pythia.transport-synthetic.v2','status':'passed','synthetic_raw_bytes':45*1024*1024,
              'scientific_invocations':0,'wall_seconds':time.perf_counter()-wall,'archive_receipt':receipt,
              'entry_sha256':hashlib.sha256((root/'cloud_private_split_entry.py').read_bytes()).hexdigest(),
              'test_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (root/'TRANSPORT_TEST_RECEIPT.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'status':'passed','archive_bytes':receipt['total_bytes'],'archive_cap':16*3*1024*1024,'scientific_invocations':0}))


if __name__ == '__main__':
    main()

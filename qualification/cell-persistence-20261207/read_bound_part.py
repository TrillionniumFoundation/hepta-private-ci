"""Read an immutable source chunk for an authenticated create-only transfer."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys

manifest = json.loads(Path(sys.argv[1]).read_text())
entry = manifest['parts'][int(sys.argv[2])]
expected = manifest['original_file_version']
with Path(manifest['bundle']).open('rb') as stream:
    def version():
        status = os.fstat(stream.fileno())
        return dict(device=status.st_dev, inode=status.st_ino, size=status.st_size, mtime_ns=status.st_mtime_ns)
    assert version() == expected, 'source file version changed before chunk read'
    stream.seek(entry['offset'])
    raw = stream.read(entry['size'])
    assert version() == expected, 'source file version changed during chunk read'
assert len(raw) == entry['size']
assert hashlib.sha256(raw).hexdigest() == entry['sha256']
print(json.dumps(dict(**entry, data_base64=base64.b64encode(raw).decode())))

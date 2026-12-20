from pathlib import Path
import base64, hashlib, json, os, sys
value=json.load(sys.stdin)
index=value['index']
assert type(index) is int and 0 <= index < 64
raw=base64.b64decode(value['data_base64'],validate=True)
assert len(raw)<=600000 and hashlib.sha256(raw).hexdigest()==value['sha256']
base=Path('/tmp/hepta-native-parity-20261219-5f90a61e')
base.mkdir(mode=0o700,exist_ok=True)
path=base/f'binary.xz.part-{index:03}'
try:
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
except FileExistsError:
    assert path.read_bytes()==raw
else:
    with os.fdopen(fd,'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
assert hashlib.sha256(path.read_bytes()).hexdigest()==value['sha256']
print(json.dumps({'schema':'native-parity-binary-transfer-part-v1','index':index,'bytes':len(raw),'sha256':value['sha256'],'verified':True},sort_keys=True))

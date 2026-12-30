"""Check consistency of recorded evidence. Does not authenticate its origin or install software."""
import json
from verify import HERE,verify

build=json.loads((HERE/'BUILD.json').read_bytes())
device=json.loads((HERE/'NATIVE.json').read_bytes())
if not (device['test_runtime'] is True and device['code']==-1
        and device['pre_absent'] is True and device['post_absent'] is True
        and device['installed_digest_checks']==2 and device['apk_sha256']==build['apk_sha256']
        and verify(json.dumps(device['hepta']))):
    raise ValueError('inconsistent device readout')
print('consistent')

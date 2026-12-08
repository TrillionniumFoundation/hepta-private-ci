"""Build a frozen, private CPU qualification; no task data are packaged."""
import ast
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

ROOT=Path(__file__).resolve().parent
FILES=['neuron_rebased.py','qualify_torch_rebase.py','UPSTREAM_MANIFEST.json','upstream/neuron.py','SOURCE_PROVENANCE.json']
stream=io.BytesIO();manifest={}
with tarfile.open(fileobj=stream,mode='w') as archive:
    for name in FILES:
        data=(ROOT/name).read_bytes();manifest[name]=dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
        info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o600;info.mtime=0
        archive.addfile(info,io.BytesIO(data))
payload=base64.b64encode(gzip.compress(stream.getvalue(),mtime=0)).decode()
template=ROOT/'launcher_template.py'
program=template.read_text()
program=program.replace('PACKAGE_TOKEN',repr(payload)).replace('MANIFEST_TOKEN',repr(manifest))
(ROOT/'cloud_launcher.py').write_text(program)
(ROOT/'CLOUD_SOURCE_MANIFEST.json').write_text(json.dumps(dict(files=manifest,
    launcher_bytes=len(program.encode()),launcher_sha256=hashlib.sha256(program.encode()).hexdigest()),indent=2)+'\n')
print(json.dumps(dict(bytes=len(program.encode()),sha256=hashlib.sha256(program.encode()).hexdigest())))

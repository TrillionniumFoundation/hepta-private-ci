"""Load the unchanged Hepta V5 kernel from the pinned project archive."""
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile

SOURCE="d843f786954b8d20bc523a63e401ea612a0e1175dea7a0c50240bd4dea365039"
PAYLOAD="fa04c6128e2cc199c2b46f2c36d576c939bfb9f3a597e08df602c18f13d3b2e7"
MANIFEST="5e1940751468132238546144c545670aee7262fe3250b6b66f00a6ff72c2cc44"
CORE="022ac6219a6bf566f7602a1dccf095ac486b3b112d62624d6da73c5000047c2f"
INTERVAL="a6a0e52efee1692cdc0beb598d71160f237ee00421cbfa730695847c2c9f6672"
ANCESTOR="61e71dc1f4923a6a8941592a769b857bbd2396d607c19e2f006fe3af4ea4076c"
ENTRY_PATH="research/ndu-portfolio-control/20261209/observable-control-f5db/compute/joint-generator-v1/ENTRY.py"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load(entry):
    if not __debug__:
        raise RuntimeError("enable assertions")
    if "frozen_backend" in sys.modules:
        raise RuntimeError("run from a clean process")
    src=Path(entry).read_bytes()
    assert sha(src)==SOURCE
    encoded=next(n.value.args[0].value for n in ast.parse(src).body if
                 isinstance(n,ast.Assign) and n.targets[0].id=="PAYLOAD")
    packed=base64.b85decode(encoded)
    assert sha(packed)==PAYLOAD
    with tarfile.open(fileobj=io.BytesIO(packed),mode="r:xz") as tar:
        files={}
        for m in tar:
            assert m.isfile() and m.name not in files
            files[m.name]=tar.extractfile(m).read()
    assert sha(files['SOURCE_MANIFEST.json'])==MANIFEST
    meta=json.loads(files.pop('SOURCE_MANIFEST.json'))['files']
    assert {k:dict(bytes=len(v),sha256=sha(v)) for k,v in files.items()}==meta
    assert sha(files['frozen_backend/sampled_hepta_core_v3.py'])==CORE
    assert sha(files['frozen_backend/sampled_hepta_torch_logmass_v5.py'])==INTERVAL
    with tempfile.TemporaryDirectory() as td:
        sub=Path(td)/'frozen_backend'
        sub.mkdir()
        for name in ('__init__','hepta_core','hepta_transport_stability_v3',
                     'sampled_hepta_core_v3','sampled_hepta_kernel_v3',
                     'sampled_hepta_torch_logmass_v5','sampled_hepta_inference_v3'):
            target=sub/(name+'.py')
            target.write_bytes(files['frozen_backend/'+target.name])
        sys.path.insert(0,td)
        try:
            from frozen_backend.sampled_hepta_core_v3 import SampledHeptaCore
            from frozen_backend.hepta_core import HeptaCore
        finally:
            sys.path.pop(0)
    return SampledHeptaCore, HeptaCore

"""Make one offline stdlib-only Python launcher, including the pinned HIA compiler."""
import base64
import hashlib
import json
import sys
import zlib
from pathlib import Path

here = Path(__file__).resolve().parent
repo = here.parents[2]
paths = list(here.glob("*.py")) + [here / "PROTOCOL.md", here / "FREEZE.sha256"]
paths += [here.parent / "delayed_learning" / name for name in ("owner.py", "native.py")]
paths += [repo / "research/cell-r10/hia" / name for name in
          ("kernel.py", "input/upstream.json", "input/hia_sources.zip")]
files = {str(p.relative_to(repo)): base64.b64encode(p.read_bytes()).decode() for p in paths}
raw = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
payload = base64.b64encode(zlib.compress(raw, 9)).decode()
launcher = '''import base64,hashlib,json,pathlib,runpy,sys,tempfile,zlib
raw=zlib.decompress(base64.b64decode(PAYLOAD))
assert hashlib.sha256(raw).hexdigest()==DIGEST
with tempfile.TemporaryDirectory() as temporary:
 root=pathlib.Path(temporary)
 for relative,encoded in json.loads(raw).items():
  path=root/relative
  assert path.resolve().is_relative_to(root)
  path.parent.mkdir(parents=True,exist_ok=True)
  path.write_bytes(base64.b64decode(encoded))
 script=root/'research/cell-r12/observation_replay/run.py'
 sys.path.insert(0,str(script.parent))
 sys.argv=[str(script),*sys.argv[1:]]
 runpy.run_path(str(script),run_name='__main__')
'''.replace("PAYLOAD", repr(payload)).replace("DIGEST", repr(hashlib.sha256(raw).hexdigest()))
target = Path(sys.argv[1])
target.write_text(launcher)
print(json.dumps(dict(path=str(target), bytes=target.stat().st_size,
                     sha256=hashlib.sha256(target.read_bytes()).hexdigest(), files=len(files))))

"""Build a self-contained cloud worker from pinned public research artifacts."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import urllib.request
import zlib


PIN = "b8cc0561807c4c3e4e98cadd1871edd2a89d6843"
ROOT = ("https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"
        + PIN + "/qualification/pft-anchored-head-20261210/continuation/hepta-parity/")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture-root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).parent
    manifest = json.loads((here / "INPUTS.json").read_text())
    files = {}
    for name in ["field.py", "live.py", "check.py", "PROTOCOL.md", "INPUTS.json"]:
        files[name] = (here / name).read_text()
    for name, expected in manifest["fixtures"].items():
        if args.fixture_root:
            data = (args.fixture_root / name).read_bytes()
        else:
            with urllib.request.urlopen(ROOT + name, timeout=60) as response:
                data = response.read()
        if hashlib.sha256(data).hexdigest() != expected:
            raise RuntimeError("Fixture identity mismatch: " + name)
        files["fixtures/" + name] = data.decode()
    content = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    encoded = base64.b64encode(zlib.compress(content, 9)).decode()
    template = '''import os,sys,json,zlib,base64,hashlib,tempfile,subprocess,runpy,traceback
from pathlib import Path
SOURCE_B64 = __PAYLOAD__
SOURCE_SHA = __DIGEST__
try:
    os.environ["USE_TF"] = "0"
    os.environ["USE_FLAX"] = "0"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    content=zlib.decompress(base64.b64decode(SOURCE_B64))
    assert hashlib.sha256(content).hexdigest()==SOURCE_SHA
    root=Path(tempfile.mkdtemp(prefix="pft-source-"))
    files=json.loads(content)
    for name,text in files.items():
        path=root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(text)
    Path("submitted_source.json").write_text(json.dumps({
        "archive_sha256":SOURCE_SHA,
        "files":{k:hashlib.sha256(v.encode()).hexdigest() for k,v in files.items()}},indent=2))
    packages=["transformers==4.57.3","tokenizers==0.22.1","safetensors>=0.4.3",
              "threadpoolctl>=3.2","librosa>=0.10.2"]
    install=subprocess.run([sys.executable,"-m","pip","install","--quiet",*packages],
                           text=True,capture_output=True,timeout=360)
    if install.returncode:
        raise RuntimeError("Dependency install failed: "+install.stderr[-3000:])
    sys.path.insert(0,str(root))
    runpy.run_path(str(root/"check.py"),run_name="__main__")
    runpy.run_path(str(root/"live.py"),run_name="__main__")
except Exception:
    Path("failure.json").write_text(json.dumps({"traceback":traceback.format_exc()},indent=2))
    raise
'''
    source = template.replace("__PAYLOAD__", repr(encoded)).replace(
        "__DIGEST__", repr(hashlib.sha256(content).hexdigest()))
    args.output.write_text(source)
    print(json.dumps({"worker": str(args.output), "bytes": len(source.encode()),
                      "sha256": hashlib.sha256(source.encode()).hexdigest(),
                      "payload_sha256": hashlib.sha256(content).hexdigest()}))


if __name__ == "__main__":
    main()

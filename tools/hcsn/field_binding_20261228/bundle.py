"""Compact optional packaging for an offline Rust host without a full repository checkout."""
import argparse
import base64
from pathlib import Path
import zlib
import run
from source import canon, digest, read
import trial

TEMPLATE = """# Offline temporary workspace, including the five unmodified pinned Rust files.
import base64, json, pathlib, subprocess, sys, tempfile, zlib
contents = json.loads(zlib.decompress(base64.b64decode({data!r})))
with tempfile.TemporaryDirectory(prefix="pft-offline-") as name:
    base = pathlib.Path(name).resolve()
    for file, content in contents.items():
        if pathlib.Path(file).name != file:
            raise ValueError("non-local filename")
        (base/file).write_bytes(content.encode())
    cmd = [sys.executable, '-B', str(base/'run.py'), str(base), '--inputs', str(base/'INPUT.json')]
    subprocess.run(cmd + sys.argv[1:], check=True)
"""


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for key in ('rust', 'inputs', 'output'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    files = {k:v.decode() for k,v in run.sources(args.rust)}
    for name in ['run.py', 'trial.py', 'source.py', 'projection.py', 'main.rs', 'sandbox.rs']:
        files[name] = (run.BASE/name).read_bytes().decode()
    files['INPUT.json'] = read(args.inputs, trial.PIN).decode()
    packed = base64.b64encode(zlib.compress(canon(files), 9)).decode()
    raw = TEMPLATE.format(data=packed).encode()
    with args.output.open('xb') as f:
        f.write(raw)
    print(len(raw), digest(raw))


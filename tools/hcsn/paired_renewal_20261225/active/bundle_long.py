"""Bundle exactly the experiment sources and two non-overlapping slices of public data."""

from pathlib import Path
import base64, lzma, hashlib, sys

root = Path(__file__).resolve().parent
payload = Path(sys.argv[1]).read_bytes()
assert (
    hashlib.sha256(payload).hexdigest()
    == "86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed"
)
packed = base64.b85encode(
    lzma.compress(payload[:327683] + payload[700000 : 700000 + 131073])
)
pairs = (root.parent / "paired.py").read_text().split("def decode(")[0]
pairs = pairs.replace(
    'json.loads(Path(__file__).with_name("curve.json").read_text())',
    (root.parent / "curve.json").read_text().strip(),
)
base = "\n".join(
    line
    for line in (root / "byte_net.py").read_text().splitlines()
    if not line.startswith("from paired import ")
)
code = "\n".join(
    line
    for line in (root / "maturity.py").read_text().splitlines()
    if not line.startswith(("from paired import ", "import byte_net as "))
)
addon = "\n".join(
    line
    for line in (root / "longer.py").read_text().split("if __name__")[0].splitlines()
    if not line.startswith(("from paired import ", "import maturity as "))
)
source = (
    pairs
    + "\nimport types,base64,lzma\noriginal=types.ModuleType('original')\noriginal.__dict__.update(globals())\nexec("
    + repr(base)
    + ",original.__dict__)\n"
    + "\nbase=types.ModuleType('maturity')\nbase.__dict__.update(globals())\nexec("
    + repr(code)
    + ",base.__dict__)\n"
    + addon
    + "\npayload=lzma.decompress(base64.b85decode("
    + repr(packed)
    + '))\nrun_long(payload[:327683],payload[327683:],"cuda")\n'
)
assert len(source.encode()) < 256 * 1024
compile(source, "longrun.py", "exec")
print(source, end="")

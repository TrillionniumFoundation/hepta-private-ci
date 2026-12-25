"""Produce the self-contained T4 source without uploading an archive or any credentials."""

from pathlib import Path
import base64, lzma, hashlib, sys

root = Path(__file__).resolve().parent
payload = Path(sys.argv[1]).read_bytes()
assert (
    hashlib.sha256(payload).hexdigest()
    == "86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed"
)
packed = base64.b85encode(lzma.compress(payload[:327683]))
pairs = (root.parent / "paired.py").read_text().split("def decode(")[0]
pairs = pairs.replace(
    'json.loads(Path(__file__).with_name("curve.json").read_text())',
    (root.parent / "curve.json").read_text().strip(),
)
module = "\n".join(
    line
    for line in (root / "byte_net.py").read_text().splitlines()
    if not line.startswith("from paired import ")
)
source = (
    pairs
    + "\n"
    + module
    + "\nimport lzma,base64\nrun(lzma.decompress(base64.b85decode("
    + repr(packed)
    + ')), "cuda")\n'
)
assert len(source.encode()) < 256 * 1024
compile(source, "language.py", "exec")
print(source, end="")

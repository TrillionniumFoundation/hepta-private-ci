"""Print the exact self-contained runtime job source, including the sample hashes."""
from pathlib import Path
import base64
import zlib

D=Path(__file__).resolve().parent
print('from pathlib import Path\nimport subprocess,base64,zlib\nimport numpy as np\nfrom PIL import Image')
data=base64.b64encode(zlib.compress((D/'manifest.jsonl').read_bytes(),9))
print("Path('manifest.jsonl').write_bytes(zlib.decompress(base64.b64decode(%r)))"%data)
for f,first,last in [('decode.py','def read_frames','def pictures'),('vlm.py','def views','def run')]:
    text=(D/f).read_text()
    print(text[text.index(first):text.index(last)])
print((D/'gpu.py').read_text())

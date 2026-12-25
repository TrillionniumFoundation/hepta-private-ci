"""Build a single private Colab payload from the public corpus prefix and CUDA files."""

import base64, hashlib, lzma, sys
from pathlib import Path
from cuda_learn import SOURCE, TEXT, CURVE_HASH

root = Path(__file__).resolve().parent
cur = (root.parent / "curve.json").read_bytes()
binary = (root / "age_kernel.cu").read_bytes() + (root / "train_age.cu").read_bytes()
text = Path(sys.argv[1]).read_bytes()[:327683]
for blob, h in [(text, TEXT), (cur, CURVE_HASH), (binary, SOURCE)]:
    if hashlib.sha256(blob).hexdigest() != h:
        raise ValueError("binding")
source = (root / "cuda_learn.py").read_text().split("if __name__")[0]
source += """
import base64,lzma,tempfile,subprocess
def unblob(b):return lzma.decompress(base64.b85decode(b))
"""
for key, b in [("CUDA", binary), ("TABLE", cur), ("CORPUS", text)]:
    source += key + "=unblob(" + repr(base64.b85encode(lzma.compress(b))) + ")\n"
source += """
if digest(CUDA)!=SOURCE:raise ValueError("source")
with tempfile.TemporaryDirectory() as folder:
    fn=Path(folder)/'train.cu'
    obj=Path(folder)/'training.so'
    fn.write_bytes(CUDA)
    subprocess.run(['nvcc','-O3','-std=c++17','-arch=sm_75','-shared','-Xcompiler','-fPIC',str(fn),'-lcublas','-o',str(obj)],check=True)
    train(obj,TABLE,CORPUS,'training.npz',75)
"""
compile(source, "training.py", "exec")
if len(source.encode()) > 256 * 1024:
    raise ValueError("payload")
print(source, end="")

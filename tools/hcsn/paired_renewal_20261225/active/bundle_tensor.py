"""Rebuild the private T4 comparison using unmodified functions and 40 SHD train projections."""

from pathlib import Path
from hashlib import sha256
import sys, ast, base64, zlib
import torch
from shd_reversible import inputs
from hit_label import lookup
from renewal_speech import axes


def parts(name, keys):
    src = Path(name + ".py").read_text()
    keep = [
        n
        for n in ast.parse(src).body
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in keys
    ]
    assert len(keep) == len(keys)
    return "\n\n".join(ast.get_source_segment(src, n) for n in keep) + "\n"


def payload(x, key):
    a = x.detach().contiguous().numpy().tobytes()
    blob = base64.b64encode(zlib.compress(a, 9)).decode()
    return f"{key}=unpack({blob!r},{sha256(a).hexdigest()!r},{tuple(x.shape)!r},{x.dtype})\n"


def build(path):
    torch.set_num_threads(1)
    xy = inputs(path)[0]
    x = xy[0][:40] @ axes(*xy, "pca")
    co = lookup()
    script = """import base64,zlib,hashlib,json,math,sys,torch
from time import perf_counter
from pathlib import Path
digests=[]
def unpack(src,digest,shape,dtype):
    data=zlib.decompress(base64.b64decode(src,validate=True))
    assert hashlib.sha256(data).hexdigest()==digest
    digests.append(digest)
    return torch.frombuffer(bytearray(data),dtype=dtype).reshape(shape)
"""
    script += payload(x, "X") + payload(co, "co")
    quote = Path("../quotes.py").read_text()
    script += quote[quote.index("R, DELTA,") : quote.index("def integral(")]
    script += "DISCOUNT=LAM=.8\nN=32\nRHO=1.6/(1.6+.8)\nSTART=-1.25\nDENSITY=32\nCELLS=1024\nEND=START+CELLS/DENSITY\n"
    for name, keys in [
        ("abandonment", ["rate"]),
        ("hit_label", ["table"]),
        ("dual_hit", ["rates"]),
        ("renewal_hit", ["green_factors", "left_sum", "right_after", "green"]),
        ("renewal_speech", ["motion", "sequence"]),
        (
            "renewal_tensor",
            [
                "factors",
                "state_y",
                "parameters",
                "odds",
                "reference",
                "transpose",
                "TensorWalk",
            ],
        ),
        ("renewal_native", ["reprice"]),
        ("tensor_trial", ["tensor_test"]),
    ]:
        script += parts(name, keys)
    script += """
cpu=len(sys.argv)==2 and sys.argv[1]=="--cpu-check"
device="cpu" if cpu else "cuda"
if not cpu:
    assert "T4" in torch.cuda.get_device_name(0)
check=int(torch.arange(1009,device=device,dtype=torch.int64).square().sum())
assert check==sum(j*j for j in range(1009))
result=tensor_test(X,co,device)
result.update(check=check,input_sha256=digests,source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),model="cpu" if cpu else torch.cuda.get_device_name(0))
text=json.dumps(result,separators=(',',':'),allow_nan=False)
if cpu:
    print(text)
else:
    Path("tensor_cuda.json").write_text(text+"\\n")
"""
    compile(script, "tensor.py", "exec")
    assert len(script.encode()) < 256 * 1024
    return script


if __name__ == "__main__":
    print(build(sys.argv[1]), end="")

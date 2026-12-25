"""Produce a self-contained T4 task from five small modules and two public text slices."""

import base64
import hashlib
import lzma
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
text = Path(sys.argv[1]).read_bytes()
if (
    hashlib.sha256(text).hexdigest()
    != "86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed"
):
    raise ValueError("text")
buf = text[:327683] + text[700000:831073]
pairs = (
    (root.parent / "paired.py")
    .read_text()
    .split("def decode(")[0]
    .replace(
        'json.loads(Path(__file__).with_name("curve.json").read_text())',
        (root.parent / "curve.json").read_text().strip(),
    )
)
code = {
    "paired": pairs,
    "quotes": (root.parent / "quotes.py").read_text().split("def velocity(")[0],
}
for name in ("abandonment", "byte_net", "maturity", "option_net"):
    code[name] = (root / (name + ".py")).read_text().split("if __name__")[0]
loader = """import types,sys,base64,lzma,torch
torch.set_num_threads(1)
def install(name,source):
    if name in sys.modules:raise ValueError(name)
    mod=types.ModuleType(name)
    sys.modules[name]=mod
    exec(compile(source,name+'.py','exec'),mod.__dict__)
"""
for name, source in code.items():
    compile(source, name + ".py", "exec")
    loader += f"install({name!r},{source!r})\n"
loader += """
import option_net as app
table=app.check()
if any(x["err"]>5.e-6 or x["derivative"]>5.e-5 for x in table["curves"].values()):
    raise ArithmeticError("tables")
"""
loader += (
    "payload=lzma.decompress(base64.b85decode("
    + repr(base64.b85encode(lzma.compress(buf)))
    + "))\n"
)
loader += 'app.run(payload[:327683],payload[327683:],"cuda")\n'
if len(loader.encode()) >= 256 * 1024:
    raise ValueError(len(loader))
compile(loader, "choice.py", "exec")
print(loader, end="")

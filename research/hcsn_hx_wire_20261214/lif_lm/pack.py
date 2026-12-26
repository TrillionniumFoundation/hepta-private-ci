"""Reuse the original language-model protocol, never changing its source."""
from pathlib import Path
import ast
import hashlib
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
OLD_SHA = "691054f902e624365314b56ea8e14dd8a7b0c7d60e5b2ee019afef4b1730b07a"


def source():
    module = ast.parse((BASE / "cuda_hx.py").read_text())
    stmt, = (s for s in module.body if isinstance(s, ast.Assign)
             and any(getattr(n, "id", None) == "SOURCE" for n in s.targets))
    prefix = ast.literal_eval(stmt.value).split('extern "C"', 1)[0]
    assert "reduce_rows" in prefix
    return prefix + (HERE / "kernel.cu").read_text()


def replace_once(data, old, new):
    if data.count(old) != 1:
        raise ValueError(f"expected one occurrence of {old!r}")
    return data.replace(old, new)


def payload():
    prev = subprocess.check_output([sys.executable, "-B", str(BASE / "language/pack.py")])
    if hashlib.sha256(prev).hexdigest() != OLD_SHA:
        raise ValueError("original language worker changed")
    module = (BASE / "cuda_hx.py").read_text()
    driver = module[module.index("def compiler():"):module.index("_KERNELS = {}")]
    driver = driver.replace("forward_hx", "forward_lif").replace("backward_hx", "backward_lif")
    # The compiler and stream-aware launcher run in their own namespace.
    lif = ("import sys, ctypes as ct, torch\nfrom pathlib import Path\nSOURCE = "
           + repr(source()) + "\n" + driver + (HERE / "operator_lif.py").read_text())
    before, main = prev.decode().split('if __name__=="__main__":')
    before = replace_once(before,
        'tags=("hx","leak","attn","front","hybrid","front_leak")',
        'tags=("lif","leak","hx")')
    before = replace_once(before, 'tags[2*i:]+tags[:2*i]', 'tags[i:]+tags[:i]')
    before = replace_once(before,
        'm=Boundary.apply(self.drive(z),self.recur,self.tbl)',
        'm=transmit(self.tag,self.drive(z),self.recur,self.tbl)')
    before = replace_once(before,
        'z=losses(m,test).cpu().numpy().astype(float)',
        'with Events(tag) as counts:\n            z=losses(m,test).cpu().numpy().astype(float)')
    before = replace_once(before, 'return dict(tag=tag,seed=seed,',
        'return dict(**counts.record(),tag=tag,seed=seed,')
    before = replace_once(before, 'tbl=tables()',
        'tbl=tables()\n    checks=cuda_lif.verify()')
    before = replace_once(before, 'result=dict(torch=str(torch.__version__)',
        'result=dict(verify=checks,torch=str(torch.__version__)')
    main = replace_once(main,'assert len(out)<11300',
        'if len(out.encode())>=11000: raise ValueError("result too large")')
    code = (before + "\ncuda_lif=sys.modules['cuda_lif']=types.ModuleType('cuda_lif')\n"
            + "exec(compile(" + repr(lif) + ", 'cuda_lif', 'exec'),cuda_lif.__dict__)\n"
            + (HERE / "events.py").read_text() + '\nif __name__=="__main__":' + main)
    compile(code, "hx_lif_lm", "exec")
    compile(lif, "cuda_lif", "exec")
    return code.encode()


if __name__ == "__main__":
    sys.stdout.buffer.write(payload())

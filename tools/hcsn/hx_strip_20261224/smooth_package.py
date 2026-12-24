"""Build a paired run with unchanged archived linear interpolation and a C1 variant."""

from pathlib import Path
import sys
from adjoint import CPP
from mnist_package import build_mnist


def build_smooth():
    code = build_mnist()
    tile = Path(__file__).with_name("spline_tile.hpp").read_text()
    smooth = (
        CPP[: CPP.index("struct Tile")] + tile + "\n" + CPP[CPP.index("template<bool reverse>") :]
    )
    changes = [
        ("class Kernel:", "QUADRATIC = " + repr(smooth) + "\n\nclass Kernel:"),
        ("def __init__(self, device, dtype):", "def __init__(self, device, dtype, quadratic):"),
        ('else "") + CPP', 'else "") + (QUADRATIC if quadratic else CPP)'),
        (
            "def kernel(device, dtype):\n    return Kernel(device, dtype)",
            "def kernel(device, dtype, quadratic=False):\n    return Kernel(device, dtype, quadratic)",
        ),
        (
            "def forward(ctx, x, table, anchor):",
            "def forward(ctx, x, table, anchor, quadratic):\n        ctx.quadratic = quadratic",
        ),
        (
            "return kernel(x.device, x.dtype)(x, table, anchor)",
            "return kernel(x.device, x.dtype, quadratic)(x, table, anchor)",
        ),
        (
            "return kernel(x.device, x.dtype)(x, table, ctx.anchor, grad), None, None",
            "return kernel(x.device,x.dtype,ctx.quadratic)(x,table,ctx.anchor,grad), None, None, None",
        ),
        (
            "Boundary.apply(x, self.pairs, self.anchor)",
            "Boundary.apply(x, self.pairs, self.anchor, self.quadratic)",
        ),
        ("def __init__(self, features=8):", "def __init__(self, features=8, quadratic=False):"),
        (
            "self.transport = FastLayer(self.transport)",
            "self.transport = FastLayer(self.transport)\n        self.transport.quadratic=quadratic",
        ),
        (
            "    net = FastNet()\n",
            "    net = FastNet(quadratic=True)\n    ref.transport.transport.fields = SmoothTable()\n",
        ),
        ("Boundary.apply(x, op.pairs, op.anchor)", "Boundary.apply(x, op.pairs, op.anchor, True)"),
        ("Boundary.apply(d, op.pairs, op.anchor)", "Boundary.apply(d, op.pairs, op.anchor, True)"),
        (
            '    if name.startswith("fast"):',
            '    if name=="quadratic":\n        return FastNet(98,True)\n    if name.startswith("fast"):',
        ),
        (
            "    results = []",
            "    t=time.perf_counter()\n    kernel(x.device,x.dtype,True)\n    sync(device)\n    new_compile=time.perf_counter()-t\n    checks=verification(device,torch.float32)\n    results = []",
        ),
        ("        modes = ARMS.copy()", '        modes = ["quadratic","fast","attention"]'),
        (
            "        compile=compilation,",
            "        compile=compilation, new_compile=new_compile, checks=checks,",
        ),
        ('with open("mnist.json",', 'with open("smooth.json",'),
    ]
    for old, new in changes:
        if code.count(old) != 1:
            raise ArithmeticError(old)
        code = code.replace(old, new)
    compile(code, "smooth.py", "exec")
    return code


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build_smooth())

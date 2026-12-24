"""Separate additive row/column offsets before computing the low-precision Gram matrix."""

from pathlib import Path
import sys
import torch

from patch_package import build_patch


# GRAM
def centered_normal(D, Y, reg):
    n, width = D.shape
    ones = reg.new_ones(n)
    col = D.mean(dim=0, dtype=torch.double)
    row = D.mean(dim=1, dtype=torch.double) - col.mean()
    U = torch.stack([ones, row], 1)
    V = torch.stack([col, reg.new_ones(width)], 1)
    inner = U.T @ U
    # Split high-energy terms V (U^T D) exactly from the squared residual.
    cross = reg.new_zeros((2, width))
    residual_gram = reg.clone()
    rhs = reg.new_zeros(width, Y.shape[1])
    for start in range(0, n, 2048):
        d = D[start : start + 2048].double()
        u = U[start : start + 2048]
        cross.addmm_(u.T, d)
        rhs.addmm_(d.T, Y[start : start + 2048].double())
        centered = (d - (col + row[start : start + 2048, None])).float()
        residual_gram.add_((centered.T @ centered).double())
    part = V @ (cross - 0.5 * (inner @ V.T))
    normal = residual_gram + part + part.T
    return 0.5 * (normal + normal.T), rhs


# ENDGRAM
def build_centered():
    src = build_patch()
    a = src.index("    normal = reg.clone()")
    b = src.index("    L, status", a)
    src = src[:a] + "    normal,rhs=centered_normal(D,Y,reg)\n" + src[b:]
    helper = Path(__file__).read_text().split("# GRAM\n")[1].split("# ENDGRAM\n")[0]
    src = src.replace("def descriptor(x):", helper + "def descriptor(x):")
    src = src.replace('with open("local.json",', 'with open("centered.json",')
    if src.count("centered_normal(") != 2 or src.count('with open("centered.json",') != 1:
        raise ArithmeticError("bundle mismatch")
    compile(src, "centered.py", "exec")
    return src


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build_centered())

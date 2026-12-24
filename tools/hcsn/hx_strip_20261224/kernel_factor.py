"""Cholesky normalization by the center penalty, preserving the same kernel objective."""

import sys
from pathlib import Path
import torch
from patch_package import build_patch


# PRECONDITION
def penalty_factor(D, Y, reg, linear):
    n, width = D.shape
    L, failed = torch.linalg.cholesky_ex(reg)
    rhs = reg.new_zeros(width, Y.shape[1])
    if int(failed):
        return L, failed, rhs
    if linear:
        # A linear head has a scalar diagonal penalty.
        normal = reg.clone()
        for j in range(0, n, 2048):
            X = D[j : j + 2048].double()
            normal.addmm_(X.T, X)
            rhs.addmm_(X.T, Y[j : j + 2048].double())
        out, status = torch.linalg.cholesky_ex(normal)
        return out, status, rhs
    F = L.float()
    A = torch.eye(width, dtype=reg.dtype, device=D.device)
    for j in range(0, n, 4096):
        X = D[j : j + 4096]
        Z = torch.linalg.solve_triangular(F, X.T, upper=False)
        A.add_((Z @ Z.T).double())
        rhs.addmm_(X.T.double(), Y[j : j + 4096].double())
    U, status = torch.linalg.cholesky_ex((A + A.T) * 0.5)
    return L @ U, status, rhs


# ENDPRE
def build_factor():
    src = build_patch()
    head = Path(__file__).read_text().split("# PRECONDITION\n")[1].split("# ENDPRE\n")[0]
    first = src.index("    normal = reg.clone()")
    last = src.index("    fallback = int(status)", first)
    src = src[:first] + "    L,status,rhs=penalty_factor(D,Y,reg,linear)\n" + src[last:]
    src = src.replace("def descriptor(x):", head + "def descriptor(x):")
    src = src.replace('with open("local.json",', 'with open("penalty.json",')
    if src.count("penalty_factor(") != 2 or src.count('with open("penalty.json",') != 1:
        raise ArithmeticError("bundle")
    compile(src, "penalty.py", "exec")
    return src


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build_factor())

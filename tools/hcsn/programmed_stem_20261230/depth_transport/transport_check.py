"""Algebraic layer-average identities, variable writes and conditioned readout factors."""
import argparse
import json
from pathlib import Path
import numpy as np

import batch as api


def check(cond):
    if not cond:
        raise ArithmeticError("layer transport identity")


def identities(n, gen):
    i = np.arange(1, n+1)
    gain = {"prefix": n/i, "uniform": np.full(n, 2*n/(n+1)), "original": np.ones(n)}
    q = gen.uniform(-4., 4., size=(64, 1, 7))
    arbitrary = gen.uniform(-4., 4., size=(64, n, 7))
    z = np.cumsum(arbitrary, axis=1)/n
    tests = {}
    for mode, scale in gain.items():
        kernel = np.cumsum(scale[::-1])[::-1]/(n*n)
        measured = z*scale[None, :, None]
        error = abs(measured.mean(1)-(arbitrary*kernel[None, :, None]).sum(1)).max()
        check(error < 1.e-12)
        mass = (n+1)/(2*n) if mode=="original" else 1.
        check(abs(kernel.sum()-mass) < 1.e-14)
        if mode == "prefix":
            residual = abs(measured-q)
            allowance = np.cumsum(abs(arbitrary-q),axis=1)/i[None, :, None]
            check((residual<=allowance+1.e-13).all())
            check(abs(measured).max()<=4.+1.e-14)
        common = np.repeat(q, n, axis=1)
        return_path = np.cumsum(common, axis=1)/n*scale[None, :, None]
        check(abs(return_path.mean(1)-q[:,0]*mass).max()<1.e-12)
        tests[mode] = {"sum":float(kernel.sum()), "first":float(kernel[0]), "last":float(kernel[-1]),
                       "variable_mean_error":float(error), "constant_target_max_layer_error":
                       float(abs(return_path-q).max())}
    return tests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    gen = np.random.default_rng(20261230)
    out = {str(n): identities(n, gen) for n in (1, 2, 12, 15, 19, 64)}
    s = json.dumps(out, indent=2, sort_keys=True, allow_nan=False)+"\n"
    if args.save:
        with args.save.open("x") as f:
            f.write(s)
    else:
        check((api.HERE/"TRANSPORT.json").read_text()==s)
    print("Verified constant and variable field identities for six depths.")


if __name__ == "__main__":
    main()

"""Fit the same one-dimensional decision, using a spatial median of frame changes."""
from pathlib import Path
import sys
import selector


def median(x):
    f=x[0][:,1796:4100].reshape(-1,3,768)
    # The lower median limits the influence of motion confined to a few pixels.
    delta=(f[:,2]-f[:,1]).abs().median(1).values
    return delta,f.eq(0).all(2).all(1)


def run(*args):
    selector.run(*args,statistic=median)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))

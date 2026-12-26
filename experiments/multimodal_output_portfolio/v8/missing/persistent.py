"""Both observed frame changes must exceed the FIT-calibrated threshold."""
from pathlib import Path
import sys
import selector


def sustained(x):
    f=x[0][:,1796:4100].reshape(-1,3,768)
    changes=f.diff(dim=1).square().mean(2).sqrt()
    return changes.amin(1),f.eq(0).all(2).all(1)


def run(*args):
    selector.run(*args,statistic=sustained)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))

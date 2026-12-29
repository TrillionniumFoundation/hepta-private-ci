"""Set only the exact local frozen source paths; do not import candidates."""
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]


def paths():
    wanted=[ROOT/'source',ROOT/'source/bridge',ROOT/'dependencies/window/source',
        *(ROOT/'vendor_b2'/x for x in ('runner','research','core','vendor'))]
    for p in wanted:
        if not p.is_dir() or any(x.is_symlink() for x in (p,*p.parents)):
            raise ValueError('Exact nonsymlink frozen import closure')
    sys.path[:0]=[str(p) for p in wanted]
    return ROOT

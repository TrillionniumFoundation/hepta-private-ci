"""Reproduce the exact single-file source for the interruption experiment."""
from pathlib import Path
import hashlib
import sys


def source():
    root=Path(__file__).resolve().parent
    a=(root/'switch.py').read_text()
    b=(root/'interruption.py').read_text()
    cut=a.index('def fit(')
    after=b.index('ARM2=')
    raw=(a[:cut]+b[after:]).encode()
    compile(raw,'interrupt_cloud.py','exec')
    return raw


if __name__=='__main__':
    raw=source()
    with Path(sys.argv[1]).open('xb') as f:
        f.write(raw)
    print(len(raw),hashlib.sha256(raw).hexdigest())

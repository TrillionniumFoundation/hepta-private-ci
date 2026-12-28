"""Bind only the aggregate sufficient statistics into a standalone GPU program."""
from pathlib import Path
import sys


def bind(template,source):
    data=source.read_bytes()
    return template.read_bytes()+b"\nrun("+repr(data).encode("ascii")+b")\n"


if __name__=="__main__":
    sys.stdout.buffer.write(bind(*map(Path,sys.argv[1:])))

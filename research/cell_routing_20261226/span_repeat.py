"""One-host reproduction of the projected four-rank trial."""
import os
from pathlib import Path
import sys

from collect_repeat import repeat
from span_cluster import publish


if __name__=="__main__":
    os.umask(0o077)
    tmp,library,fixtures,root,scored = (Path(p).resolve() for p in sys.argv[1:])
    def report(src,public,dest):
        publish(src,public,scored,dest)
    repeat(tmp,library,fixtures,root,reporter=report)

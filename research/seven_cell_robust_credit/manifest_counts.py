"""Count only successful manifest opens, never retaining their paths or arguments."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys

from cache_tasks import require
from version_counts import observe


def sample(binary,source,native):
    record,diagnostic = observe(binary,source,native,["-s","320","-z","-e","trace=openat"])
    count = len(re.findall(rb'openat\([^\n]*?"/[^"\n]*/agent\.toml",',diagnostic))
    require(count>0,"manifest reads")
    return dict(record,manifest=count)


if __name__=="__main__":
    os.umask(0o077)
    old,new,source,native = map(Path,sys.argv[1:])
    runs = [sample(f,source,native) for f in (old,new,new,old)]
    require(len({r["transcript"] for r in runs})==len({r["receipt"] for r in runs})==1,"same question")
    print(json.dumps(dict(images=[sha256(f.read_bytes()).hexdigest() for f in (old,new)],
                          records=runs),sort_keys=True,indent=2))

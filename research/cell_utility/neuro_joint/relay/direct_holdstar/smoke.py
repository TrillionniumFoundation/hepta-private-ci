"""Small five-arm integration exercise on synthetic input."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_process.test_process import sample
from ..model import check
from .client import Cluster
from .lock import bind
from .reference import reference_paths
from .run import measure


def smoke(*args):
    with TemporaryDirectory() as tmp:
        _,_,_,_,_,records = bind(*args,Path(tmp),smoke=True)
        waves = sample()
        refs = reference_paths(waves)
        with Cluster(records) as cluster:
            for first in (0,7):
                outcomes,_ = measure(cluster,waves,0,first,refs[first],repeats=1)
                check(outcomes["raw"]["digest"]==refs[first]["raw"][1]["digest"],"cycle")
        check(cluster.version==80,"exercise count")
    return cluster.version


if __name__=="__main__":
    print(smoke(*sys.argv[1:]))

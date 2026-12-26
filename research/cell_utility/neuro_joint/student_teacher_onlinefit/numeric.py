"""Freeze solver outcomes and timing before loading any offline target coefficients."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from . import native as n

s=n.s
FILES=("stream.json","kernel.cc","native.py","numeric.py","test_native.py")


def identity():
    return {k:sha256((s.HERE/k).read_bytes()).hexdigest() for k in FILES}


def summarize(stats):
    changed=np.flatnonzero(stats["changed"])[1:]
    check=s.check
    check(stats.shape==(s.COUNT,) and stats[0]["changed"]==1)
    active=stats[changed]
    restored=stats["q"][:,5,:]
    check(np.array_equal(restored,restored[::-1]) and np.array_equal(restored[0],restored[216]))
    check(np.all(np.isin(stats["code"][:,5],[0,-2,-3])))
    check(np.all((stats["changed"]==0)==(stats["code"][:,5]==-2)))
    check(np.all((stats["fallback"]==3)==(stats["code"][:,5]==-3)))
    check(max(abs(restored.ravel().astype(np.int64)))<=8*s.Q)
    check(np.all(stats["products"]<=np.asarray(n.CHECKS)))
    attempt=active["code"][:,:5].ravel().tolist()
    return dict(active=len(changed),primary_codes=Counter(k for k in attempt if k!=-1),
                first_pass=Counter(active["used"].tolist()),fallthrough=Counter(active["fallback"].tolist()),
                resets=int(active["reset"].sum()),boot=stats[0]["code"].tolist(),
                boot_recovery=int(stats[0]["fallback"]),matvec=int(active["products"].max(axis=1).sum()),
                preconditioners=int(active["preconditioners"].max(axis=1).sum()),
                distinct=len({v.tobytes() for v in restored}),trace=sha256(stats.tobytes()).hexdigest(),
                target=sha256(restored.tobytes()).hexdigest())


def run(source,output):
    start=s.clock.now()
    files=identity()
    edits,tables=s.load(source)
    loading=s.clock.timing(start)
    with TemporaryDirectory() as directory:
        stamp=s.clock.now()
        lib,info=n.build(Path(directory))
        build=s.clock.timing(stamp)
        records={}
        timing={}
        for label,order in (("forward",n.METHODS),("reverse",n.METHODS[::-1])):
            costs={}
            for name in order:
                result,costs[name]=n.execute(lib,name,edits,tables)
                if name in records:
                    s.check(np.array_equal(result,records[name]))
                else:
                    records[name]=result
            timing[label]=costs
    finish=s.clock.now()
    summary={k:summarize(records[k]) for k in n.METHODS}
    body=b"".join(records[k].tobytes() for k in n.METHODS)
    s.check(files==identity())
    with output.open("xb") as file:
        file.write(body)
    return dict(files=files,library=info,methods=summary,bytes=len(body),
                archive=sha256(body).hexdigest()),dict(load=loading,build=build,methods=timing,
                save=s.clock.timing(finish),total=s.clock.timing(start))


if __name__=="__main__":
    s.check(len(sys.argv)==4)
    s.t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))

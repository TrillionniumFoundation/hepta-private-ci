"""Re-read all pinned public source objects prior to a codec replay."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
from pathlib import Path
import platform
import sys
import tempfile

import numpy as np

from talk_peer import observe
from talk_data import INFO,need,prepare
from talk_fit import wire
from talk_lex import tokenize
from talk_wire import inputs,run


def identify(args):
    x,y,s,z,t = args
    def digest(v):
        a = np.asarray(v)
        b = a.astype("<i8")
        need(np.array_equal(a,b))
        return sha256(b.tobytes()).hexdigest()
    def matrix(q):
        need(q.has_canonical_format)
        return [list(q.shape),digest(q.indptr),digest(q.indices),digest(q.data)]
    return dict(train=matrix(x),target=digest(y),source=digest(s),test=matrix(z),truth=digest(t))


def rebuild(repo,encoder,folder=None):
    with tempfile.TemporaryDirectory(dir=folder) as scratch:
        cache,words = (Path(scratch)/f for f in ("cache","words"))
        with redirect_stdout(io.StringIO()):
            prepare(repo,encoder,cache)
            tokenize(repo,encoder,cache,words)
        args = inputs(cache,words)
    facts = identify(args)
    (output,timing),notices = observe(run,*args)
    return (dict(public=INFO["commit"],files=len(INFO["files"]),design=facts,
                 machine=platform.machine(),warnings=notices,report=output),timing)


if __name__=="__main__":
    r,t = rebuild(*sys.argv[1:3])
    Path(sys.argv[3]).write_text(wire(t))
    print(wire(r),end="")

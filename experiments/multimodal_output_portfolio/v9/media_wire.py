"""Replay only selected updates at MP1, serialize and independently decode payloads.

Media are the scored spectral and luminance arrays, not speech synthesis.
"""
import io
import json
from pathlib import Path
import numpy as np
from mp1 import Trace, digest


def encoded(j, x):
    if not j:
        words = ("ANG","HAP","SAD","NEU")
        b = json.dumps(dict(zip(words, x.tolist(), strict=True)),allow_nan=False).encode()
        assert np.array_equal(x, np.array(list(json.loads(b).values())))
        return b
    dims = [(4,), (24,40), (10,10), (6,10,10)][j]
    data = np.rint(x*255).astype("u1").reshape(dims)
    stream = io.BytesIO()
    np.save(stream,data,allow_pickle=False)
    raw = stream.getvalue()
    restored = np.load(io.BytesIO(raw),allow_pickle=False)
    assert restored.shape == dims and np.array_equal(restored.flatten()/255.,x)
    return raw


def replay(test,p,expected,first,second,native):
    binary = Path(native)
    total = 0
    ncommands = 0
    physical = 0
    sessions = []
    for sid, i in enumerate(test,1):
        curr = [a[i] for a in p[0]]
        def identities():
            return [digest(np.asarray(a, dtype="<f8").tobytes()) for a in curr]
        t = Trace(sid,0,digest(b"CREMA-D:v9:eta=1.5:fee=0.002:joint=.4"),identities())
        a = t.choose(-first[i])
        b = 0
        if a:
            curr[a-1] = p[1][a-1][i]
            t.refined(identities())
            b = t.choose(-second[i,a-1])
            if b:
                curr[b-1] = p[2][b-1][i]
                t.refined(identities())
                assert t.choose([0.]*5)==0
        assert (1+5*(a-1)+b if a else 0) == expected[i]
        outputs = [encoded(j,x) for j,x in enumerate(curr)]
        t.emitted([digest(x) for x in outputs])
        raw = t.replay(binary)
        sessions.append(digest((t.tsv()+raw).encode()))
        ncommands += len(raw.splitlines())
        physical += sum(map(len,outputs))
        total += sum(t.counts)
        assert t.remaining == 8704*(2-sum(t.counts))
    return dict(sessions=len(sessions), total_refinements=total, commands=ncommands,
                payloads=4*len(sessions), bytes=physical, transcript=digest("".join(sessions).encode()),
                binary=digest(binary.read_bytes()))

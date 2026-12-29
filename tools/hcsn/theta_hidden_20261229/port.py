"""Post hoc interventions at the fixed 16-step theta expert. No task labels."""
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from issuer import Q, S, canonical, digest, feature, geometry, need, prior_row, save
from hia import Kernel, initialize, pack

U = 1 << 20
SOURCE = {
    "tools/hcsn/hxpanel_20261229/policy.py": "b35f1932f4e54d7e75fd6578ed63ade35f4bb853244a5353eeb126d14248f421",
    "tools/hcsn/hxpanel_20261229/native.py": "9ee62d3c57b0f0c0738f82bf04a51b82458741c8d2760e961bfd83d903d3ca28",
    "tools/hcsn/hxpanel_20261229/forecast.py": "1bd23b996f6153765e587086f065b64fa7f34f27bce0579ac636848a57b33f77",
}


def inspect(g, diagnosis, engine):
    p = prior_row(g)
    q, moves = engine.transition(p, diagnosis["q48_positive"])
    rates = g["rates"]
    a = [math.exp(-v) for v in rates]
    b = [-math.expm1(-v) for v in rates]
    # Both modes collapse onto the current bit at unit step in binary64.
    i, j = diagnosis["indistinguishable"]["indices"]
    need(a[i] == a[j] == 0 and b[i] == b[j] == 1, "fast modes")
    d = [(u-v)/Q for u,v in zip(q,p)]
    offset = math.fsum(x * v**16 / 2 for x,v in zip(d,a))
    taps = [math.fsum(x * gain * decay**k for x, gain, decay in zip(d,b,a))
            for k in range(16)]
    lower = offset + math.fsum(min(0, x) for x in taps)
    upper = offset + math.fsum(max(0, x) for x in taps)
    hist = {}
    high, low = -S, S
    ordered = sha256()
    stack = [(0, [0.5]*len(a))]
    while stack:
        n, state = stack.pop()
        if n < 16:
            decayed = [x*rate for x,rate in zip(state,a)]
            stack.append((n+1, [x+c for x,c in zip(decayed,b)]))
            stack.append((n+1, decayed))
            continue
        h = [round(v*S) for v in state]
        need(h[i] == h[j] and min(h) >= 0 and max(h) <= S, "unit-step inputs")
        old = engine.run(p,h)
        new = engine.run(q,h)
        change = round(Fraction(new*U, S)) - round(Fraction(old*U, S))
        hist[change] = hist.get(change, 0) + 1
        high, low = max(high,new-old), min(low,new-old)
        ordered.update(old.to_bytes(8,"little") + new.to_bytes(8,"little"))
    count = sum(hist.values())
    need(count == 1 << 16 and max(abs(high/S-upper), abs(low/S-lower)) < 1e-13,
         "exhaustive extrema")
    restored, back = engine.transition(q,p)
    need(pack(restored) == pack(p), "rollback")
    return dict(source_sha256=SOURCE, histories=count, changed=count-hist.get(0,0),
                min_delta_q20=min(hist), max_delta_q20=max(hist),
                distinct_deltas=len(hist), extrema_q61=[low,high],
                expected_extrema=[lower,upper], taps=taps, offset=offset,
                input_unit_step=1, fast_pair_equal_all=True, actual_reads=engine.reads,
                scalar_writes=engine.writes, restored=True, predictions_sha256=ordered.hexdigest(),
                old_sha256=digest(pack(p)), new_sha256=digest(pack(q)))


if __name__ == "__main__":
    initialize(sys.argv[1])
    source, docs = Path(sys.argv[2]), Path(sys.argv[3])
    for path, sha in SOURCE.items():
        need(digest((source/path).read_bytes()) == sha, "source identity")
    raw = (docs/"DIAGNOSIS.json").read_bytes()
    need(digest(raw) == "288c552414bcd0238f76871ecd63a6a78f37d9eb3b61f04bc60855005ad494f3",
         "diagnostic row")
    g = geometry(docs/"GEOMETRY.json")
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
        result = inspect(g, json.loads(raw), Kernel(folder, source))
    save(sys.argv[4], canonical(result))
    print("port SHA256", digest(canonical(result)))

"""Pinned, read-only imports and fixed-likelihood tape loader."""
from pathlib import Path
import hashlib
import json
import sys

D = Path(__file__).resolve().parent
ROOT = D.parent.parent
E,W = ROOT/"engine",ROOT/"work"
SERIES = E/"joint_series_hia"
RESET = E/"joint_reset"
SCRATCH = W/"joint_reset_hia"
SERIES_REVIEW = "fcbb94988a6ed737d9fee371f42704678391f185606b91b52ed74f519e75f8d0"
PINS = {
    "joint_reset/PLAN_ZH.md":"15519e11efcc8014a07b606fab19c9ed91520497511b25ef9535754ca45e9f49",
    "joint_reset/reset.py":"588c8f76bf2c71dc1323ce8231947a830ea38cd15c6d53bd394d826ccb22cf3d",
    "joint_reset/trial.py":"a649fa91c7158ad8c91e2319fee59eb519a37123c62a66c92cf5a0cb250218c7",
    "joint_series/integer_mix.py":"bfad412dd27218efdb4fd111df754d30d6f408b906d7321acb814060b1e8b89e"
}


def check(test,reason="reset"):
    if not test:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp,"sha256").hexdigest()


def save(name,data):
    raw = (json.dumps(data,sort_keys=True,indent=1,allow_nan=False)+"\n").encode()
    path = D/name
    if path.exists():
        check(path.read_bytes()==raw,name)
    else:
        with path.open("xb") as fp:
            fp.write(raw)
    print(name,digest(path),flush=True)


def bind():
    review = SERIES/"REVIEW.sha256"
    check(digest(review)==SERIES_REVIEW)
    for line in review.read_text().splitlines():
        sha,name = line.split("  ")
        check((SERIES/name).parent==SERIES and digest(SERIES/name)==sha,name)
    for name,sha in PINS.items():
        check(digest(E/name)==sha,name)


bind()
sys.path[:0] = [str(SERIES),str(W/"np")]
from adaptive import contract
from online import decide
from series_oracle import S,P,C,START,oracle
from series_envelope import H,M,ceil,tv
from series_double import replay,mean_and_evidence
import series_native
import numpy as np

for module in ("adaptive","online","series_oracle","series_envelope","series_native",
               "series_emit","series_bridge","series_double","compare","settings"):
    check(Path(sys.modules[module].__file__).resolve().parent==SERIES,module)
series_native.SCRATCH = SCRATCH
build = series_native.build
sys.path[:0] = [str(D),str(RESET)]
from reset import infer
check(Path(sys.modules["reset"].__file__).resolve()==RESET/"reset.py")
check(Path(sys.modules["integer_mix"].__file__).resolve()==E/"joint_series/integer_mix.py")


def arrays_sha(*items):
    result = hashlib.sha256()
    for a in items:
        result.update(np.ascontiguousarray(a).tobytes())
    return result.hexdigest()


def tape(name,freeze):
    check(name in ("A","B","D"))
    src = W/"reset31"
    check(digest(src/"FREEZE.json")==freeze)
    meta = json.loads((src/"FREEZE.json").read_text())
    check(meta["n"]==2048)
    for k in ("reset.py","trial.py"):
        check(meta["code"][k]==PINS["joint_reset/"+k])
    p = src/(name+"_evidence.npz")
    sha = digest(p)
    check(meta["files"][p.name]==sha)
    with np.load(p,allow_pickle=False) as f:
        check(sorted(f.files)==["h","lm","m"])
        lm,m,h = [f[k] for k in ("lm","m","h")]
    check(lm.shape==m.shape==(2048,256,16) and h.shape==(2048,256))
    check(all(a.dtype.str=="<f8" and np.isfinite(a).all() for a in (lm,m,h)))
    check((abs(m)<=1).all())
    return sha,(lm,m,h)

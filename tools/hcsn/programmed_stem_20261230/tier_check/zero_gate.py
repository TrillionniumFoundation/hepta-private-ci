"""Seven-score zero-evidence abstention for each programmed tier. No dispatch."""
import argparse
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
TIERS = HERE.parent/"tier_intent"
NAMES = {"smoke": "SMOKE", "0.1B": "0.1B", "0.5B": "0.5B", "1B": "1B"}
RUN_SHA = "4ad17945200464ecb2c33cdfe2901f8e245118dd01de4c4c5da90daf2f196b4c"
COMPILE_SHA = "0f4a0b2ec05b89cab29d466ecc342e7e526b7506517c79bd866c947393a7d0e4"


def _validate(tier, raw):
    if tier not in NAMES or isinstance(raw, (str, bytes)):
        raise ValueError("expected a supported preset and a batch of evidence matrices")
    inputs = []
    for block in raw:
        x = np.asarray(block)
        if (x.ndim != 2 or x.shape[1] != 7 or not 1 <= len(x) <= 512
                or x.dtype.kind not in "iuf" or x.dtype.itemsize > 8
                or not np.isfinite(x).all() or x.min() < 0 or x.max() > 16):
            raise ValueError("expected 1..512 finite rows of seven scores in [0,16]")
        inputs.append(x)
    if not inputs:
        raise ValueError("expected a nonempty batch")
    return inputs, np.array([not np.any(x) for x in inputs], dtype=bool)


def _mask(zero, pred):
    a = np.asarray(pred)
    if (a.shape != (2, len(zero)) or a.dtype.kind != "i" or a.min() < -1 or a.max() > 6):
        raise ValueError("expected two rows of signed class IDs from -1 to 6")
    answer = a.astype(np.int8, copy=True)
    answer[:, zero] = -1
    return answer


def protect(tier, raw, predicted):
    """Postprocess existing [parent,both] decisions without recomputing or mutating."""
    _, zero = _validate(tier, raw)
    return _mask(zero, predicted)


def classify(tier, raw, backend=None):
    """backend(tier, raw) -> (signed decisions[2,batch], HIA call count).
    Pure zero batches never call it. Mixed batches preserve the original shape.
    """
    rows, zero = _validate(tier, raw)
    if zero.all():
        y, calls = np.full((2, len(rows)), -1, dtype="i1"), 0
    else:
        if not callable(backend):
            raise ValueError("nonzero evidence requires a model")
        raw_output, calls = backend(tier, rows)
        if type(calls) is not int or calls < 0:
            raise ValueError("invalid native-call ledger")
        y = _mask(zero, raw_output)
    return {"preset": tier, "parent": y[0].tolist(), "both": y[1].tolist(),
            "zero_count": int(zero.sum()), "hia_calls": calls,
            "model_called": not bool(zero.all()), "executed": False, "authority": "DENY_ALL"}


@lru_cache(maxsize=1)
def _libraries(repo):
    for name, expected in (("run.py", RUN_SHA), ("compile.py", COMPILE_SHA)):
        if sha256((TIERS/name).read_bytes()).hexdigest() != expected:
            raise ValueError("tier source changed")
    sys.path.insert(0, str(HERE.parent))
    from tier_intent import run
    with TemporaryDirectory(dir=HERE) as tmp:
        prog, store = run.sources(repo, Path(tmp))
        configs = {tier: prog.config_for(tier) for tier in NAMES}
    return run, store, configs


def checkpoint(repo, path):
    """Deferred dense backend. One directory must contain one complete verified preset."""
    def evaluate(tier, raw):
        run, store, cfg = _libraries(Path(repo).resolve())
        report = json.loads((TIERS/(NAMES[tier]+".json")).read_bytes())
        manifest = sha256((Path(path)/"manifest.json").read_bytes()).hexdigest()
        if (report["preset"] != tier or report["model"]["manifest"] != manifest
                or report["code"]["run.py"] != RUN_SHA):
            raise ValueError("checkpoint, code or preset differs from recorded report")
        x, ids = run.pack(raw)
        z, _ = run.forward(store, cfg[tier], Path(path), x, ids)
        tail, calls = run.memory(z, ids)
        pooled = run.scores(.81*z+.19*tail, ids)
        return run.classify(pooled, raw), calls
    return evaluate


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tier", choices=tuple(NAMES))
    p.add_argument("inputs", type=Path, help="JSON array of matrices, one per utterance")
    p.add_argument("--repo", type=Path)
    p.add_argument("--checkpoint", type=Path)
    args = p.parse_args()
    if (args.repo is None) != (args.checkpoint is None):
        p.error("supply both --repo and --checkpoint")
    fn = checkpoint(args.repo, args.checkpoint) if args.repo is not None else None
    print(json.dumps(classify(args.tier, json.loads(args.inputs.read_bytes()), fn), allow_nan=False))

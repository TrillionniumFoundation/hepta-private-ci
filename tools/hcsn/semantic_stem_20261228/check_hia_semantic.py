"""Label-free HIA replay. Export aggregate parity and arithmetic counts only."""
import argparse
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from time import perf_counter

import numpy as np

from tools.hcsn.semantic_stem_20261228 import fields, predict
from tools.hcsn.renewal_evidence_20261228 import runtime, native_fields, native_dense, native_renewal
from tools.hcsn.renewal_evidence_20261228.qualify_hia import Q, require


class Decision:
    def __init__(self, directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source = Path(__file__).with_name("q24_decide.hepta").read_bytes()
        core = assemble_program(source)
        path = Path(directory) / "q24_decide.so"
        report = build_core(core, path, backend="native", kind="shared")
        require(report["ok"] and sha256(path.read_bytes()).hexdigest() == report["artifact_sha256"],
                "semantic decision ELF")
        self.report = {k: report[k] for k in ("profile", "target", "core_sha256",
                       "artifact_sha256", "artifact_bytes", "machine_text_bytes",
                       "object_sha256", "implementation_sha256", "exports")}
        self.report["source_sha256"] = sha256(source).hexdigest()
        self.lib = ct.CDLL(str(path))
        self.fn = self.lib.q24_decide
        self.fn.argtypes, self.fn.restype = (ct.c_int64,)*4, ct.c_uint32

    def decide(self, scores):
        s = np.asarray(scores)
        require(s.dtype in (np.float32, np.float64) and s.ndim == 2 and s.shape[1] == 4
                and s.size and np.max(abs(s)) <= 16, "score range")
        words = np.rint(s.astype(float)*Q).astype(np.int64)
        result = np.array([self.fn(*row) for row in words.tolist()], dtype=np.int32)
        ordered = np.sort(words, axis=1)
        accept = ((ordered[:, -1]*1000 >= 143*Q) &
                  ((ordered[:, -1]-ordered[:, -2])*1000 >= 32*Q))
        oracle = np.where(accept, 1 + np.argmax(words, axis=1), 0)
        require(np.array_equal(result, oracle), "native threshold")
        return result

    def check(self):
        floor, gap = (143*Q+999)//1000, (32*Q+999)//1000
        rows = [[floor-1, 0, 0, 0], [floor, 0, 0, 0], [floor, floor, 0, 0],
                [floor, floor-gap+1, 0, 0], [floor, floor-gap, 0, 0],
                [floor, floor-gap-1, 0, 0], [-Q, -Q, -Q, -Q]]
        scores = np.concatenate([np.roll(np.asarray(rows)/Q, j, axis=1) for j in range(4)])
        self.decide(scores)
        for invalid in (np.zeros((2,3)), np.full((1,4), np.nan), np.full((1,4), 17.)):
            try:
                self.decide(invalid)
            except ValueError:
                continue
            raise ValueError("invalid scores reached HIA")
        return dict(integer_boundary_rows=len(scores), invalid_rejected=3)


def patterns(requests, limit):
    texts = json.loads(requests.read_bytes())
    require(isinstance(texts, list) and texts and all(type(t) is str for t in texts),
            "nonempty request-only list expected")
    words, edits = fields.compile_field()
    raw = fields.traces(texts, words, edits)
    clipped = np.clip(raw, -1, 1).reshape(-1,16)
    unique, inverse = np.unique(clipped, axis=0, return_inverse=True)
    ids = inverse.reshape(raw.shape[:2])
    # First occurrence in actual request order at the final edit generation.
    # Reserve one slot for the observed empty-evidence pattern if needed.
    ordered = list(dict.fromkeys(ids[-1].tolist()))
    empty = [i for i in ordered if not np.any(unique[i])]
    require(len(ordered) >= limit >= 2 and len(empty) == 1, "final pattern coverage")
    chosen = ordered[:limit]
    if empty[0] not in chosen:
        chosen[-1] = empty[0]
    features = fields.signals(unique[chosen].reshape(-1,4,4))
    require(any(np.any(unique[i]) for i in chosen), "expected nonempty evidence")
    return ids, len(unique), len(ordered), chosen, features


def qualify(models, requests, predictions, size, limit):
    ids, count, current, chosen, x = patterns(requests, limit)
    readout = fields.project(size)
    with np.load(predictions/(size+".npz"), allow_pickle=False) as store:
        require(np.array_equal(store["indices"], ids), "different compiled request ordering")
        require(np.array_equal(store["readout"], readout), "different projection")
        scores = store["scores"]
    meta = json.loads((predictions/(size+".json")).read_bytes())
    require(scores.shape == (count,4) and fields.digest(scores) == meta["score_hash"]
            and fields.digest(readout) == meta["readout"], "different frozen reference")
    pins = {p.name: sha256(p.read_bytes()).hexdigest() for p in
            [Path(__file__)]+[Path(m.__file__) for m in (fields,predict,native_fields,
                                                        native_dense,native_renewal,runtime)]}
    with tempfile.TemporaryDirectory(prefix="hia-semantic-") as tmp:
        decision = Decision(tmp)
        controls = decision.check()
        nonlinear = native_fields.Fields(tmp)
        recurrence = native_renewal.NativeRenewal(tmp)
        gemv = native_dense.NativeAffine(tmp)
        # Threshold-only diagnostics on all F32 scores are a separate test.
        frozen = fields.decide(scores)
        threshold_matches = int(np.count_nonzero(decision.decide(scores)==frozen))
        with runtime.Reader(models/size) as model:
            require(meta["parent"] == model.identity, "different checkpoint")
            params = model.manifest["counts"]["parameter_scalars"]
            results = []
            begin = perf_counter()
            for seq in x:
                model.used.clear()
                h, _, _, _ = nonlinear.forward(model, seq[None], gemv, recurrence)
                require(model.used == set(model.tensors), "partial checkpoint")
                y = gemv.linear(h[:, -1:, :], readout, np.zeros(4, np.float32))
                results.append(y[0,0])
            elapsed = perf_counter() - begin
            n = len(x)
            require(gemv.once == (params + readout.size+4)*n
                    and gemv.macs+gemv.rows == (4*params+readout.size+4)*n
                    and recurrence.lanes == n*4*model.cfg.width*model.cfg.layers,
                    "affine or recurrent coverage")
            native = np.asarray(results)
            predicted = decision.decide(native)
            expected = frozen[chosen]
            delta = float(np.max(abs(native-scores[chosen])))
            agreement = int(np.count_nonzero(predicted == expected))
            require(delta < 1e-4, "HIA and F32 score discrepancy")
            return dict(scope="Label-free arithmetic and decision parity. No task accuracy claim.",
                        selection="First distinct final-prefix patterns in request order, "
                        "including the observed empty pattern. No score or category selection.",
                        model=size, manifest=model.identity, field_readout=fields.digest(readout),
                        sources=pins, builds=dict(nonlinear.reports, q24_renewal=recurrence.report,
                            q24_gemv=gemv.report, q24_decide=decision.report), controls=controls,
                        requests=ids.shape[1], prefixes=ids.shape[0], all_patterns=count,
                        final_patterns=current, threshold_only_matches=threshold_matches,
                        full_patterns=n, empty_patterns=1, nonempty_patterns=n-1,
                        full_matches=agreement, reference_accepted=int(np.count_nonzero(expected)),
                        hia_accepted=int(np.count_nonzero(predicted)),
                        max_score_error=delta, projection_rows=4*n,
                        dense_positions=4*n, integer_affine_rows=gemv.rows, weight_products=gemv.macs,
                        state_pairs=recurrence.lanes, verified_forward_seconds=elapsed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for k in ("models", "requests", "predictions"):
        parser.add_argument(k, type=Path)
    parser.add_argument("size", choices=("0.1B", "0.5B", "1B"))
    parser.add_argument("--limit", type=int, default=8)
    print(json.dumps(qualify(**vars(parser.parse_args())), indent=2, allow_nan=False))

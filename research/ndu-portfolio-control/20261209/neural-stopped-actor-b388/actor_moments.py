"""All four actor-block paired moments; mechanical scope rename of qualified reader."""

import hashlib
import math

import numpy as np

from common import require


def array_sha(values):
    state = hashlib.sha256()
    for name, value in values.items():
        state.update(name.encode())
        state.update(str(value.shape).encode())
        state.update(value.tobytes(order="C"))
    return state.hexdigest()


class PairedMoments:
    def __init__(self, names):
        self.names = list(names)
        self.count = 0
        self.values = {}

    def add(self, raw, cv):
        require(list(raw) == list(cv) == self.names, "Parameter registration order changed")
        rows, vectors = [], []
        for gradients in (raw, cv):
            require(all(g is not None for g in gradients.values()), "A formerly live parameter became unused")
            vectors.append({name: g.detach().numpy().copy() for name, g in gradients.items()})
        a, b = vectors
        for name in self.names:
            x, y = a[name], b[name]
            require(x.dtype == y.dtype == np.float64 and x.shape == y.shape
                    and np.isfinite(x).all() and np.isfinite(y).all(), "Invalid complete gradient block")
            delta = y-x
            if self.count == 0:
                self.values[name] = [x.copy(), y.copy(), np.zeros_like(x), np.zeros_like(x), np.zeros_like(x)]
            else:
                mx, my, vx, vy, vd = self.values[name]
                previous_delta = my-mx
                dx, dy = x-mx, y-my
                mx += dx/(self.count+1)
                my += dy/(self.count+1)
                vx += dx*(x-mx)
                vy += dy*(y-my)
                vd += (delta-previous_delta)*(delta-(my-mx))
            rows.append({"parameter": name, "shape": list(x.shape), "scalars": x.size,
                         "raw_squared_norm": float(np.vdot(x,x)), "cv_squared_norm": float(np.vdot(y,y)),
                         "paired_delta_squared_norm": float(np.vdot(delta,delta)),
                         "raw_cv_inner_product": float(np.vdot(x,y)),
                         "raw_exactly_zero": bool((x==0).all()), "cv_exactly_zero": bool((y==0).all())})
        self.count += 1
        return {"replicate_index": self.count-1, "raw_vector_sha256": array_sha(a),
                "cv_vector_sha256": array_sha(b), "blocks": rows,
                "raw_squared_norm": math.fsum(r["raw_squared_norm"] for r in rows),
                "cv_squared_norm": math.fsum(r["cv_squared_norm"] for r in rows)}, vectors

    def save(self, destination):
        require(self.count > 1, "At least two independent replicates are needed for covariance")
        arrays, rows = {}, []
        for index, name in enumerate(self.names):
            mx, my, vx, vy, vd = self.values[name]
            for label, value in zip(("raw_mean", "cv_mean", "raw_m2", "cv_m2", "delta_m2"),
                                    self.values[name], strict=True):
                arrays[f"p{index:02d}_{label}"] = value
            tx, ty, td = (float(v.sum())/(self.count-1) for v in (vx,vy,vd))
            delta = my-mx
            require(min(tx,ty,td) >= 0, "Negative full covariance trace")
            rows.append({"parameter": name, "shape": list(mx.shape), "scalars": mx.size,
                         "raw_covariance_trace": tx, "cv_covariance_trace": ty,
                         "paired_difference_covariance_trace": td,
                         "cv_to_raw_variance_ratio": ty/tx if tx else None,
                         "raw_mean_squared_norm": float(np.vdot(mx,mx)),
                         "cv_mean_squared_norm": float(np.vdot(my,my)),
                         "paired_mean_difference_squared_norm": float(np.vdot(delta,delta))})
        with destination.open("xb") as handle:
            np.savez_compressed(handle, **arrays)
        totals = {key: math.fsum(row[key] for row in rows) for key in (
            "raw_covariance_trace", "cv_covariance_trace", "paired_difference_covariance_trace",
            "raw_mean_squared_norm", "cv_mean_squared_norm", "paired_mean_difference_squared_norm")}
        totals["cv_to_raw_variance_ratio"] = totals["cv_covariance_trace"]/totals["raw_covariance_trace"]
        se2 = totals["paired_difference_covariance_trace"]/self.count
        totals["paired_mean_discrepancy_over_trace_MCSE"] = math.sqrt(totals["paired_mean_difference_squared_norm"]/se2) if se2 else None
        return {"independent_replicates": self.count, "parameter_order": self.names,
                "blocks": rows, "whole_actor": totals,
                "statistical_scope": "Descriptive fixed-input paired sample moments; no hypothesis-test or training-benefit claim"}

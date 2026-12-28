"""Small synthetic F64 proposal; rigorous decisions belong to interval_math.py."""
import math
import numpy as np


class Problem:
    def __init__(self, logits, qs, writable, labels, alpha):
        for value in (logits, qs):
            if np.iscomplexobj(value):
                raise ValueError("complex arrays are unsupported")
        self.z = np.asarray(logits, dtype=np.float64)
        self.q = np.asarray(qs, dtype=np.float64)
        self.w = np.asarray(writable, dtype=np.int64)
        self.y = np.asarray(labels, dtype=np.int64)
        self.alpha = float(alpha)
        n, vocab = self.z.shape
        if not (1 <= n <= 4 and 2 <= vocab <= 8):
            raise ValueError("synthetic-only dimension budget exceeded")
        if (self.q.shape != (n,) or self.y.shape != (n,)
                or len(set(self.w.tolist())) != len(self.w)
                or not np.isin(self.y, self.w).all()
                or not ((self.w >= 0) & (self.w < vocab)).all()):
            raise ValueError("inconsistent labels or dimensions")
        if (not np.isfinite(self.z).all() or not np.isfinite(self.q).all()
                or not np.isfinite(self.alpha) or self.alpha <= 0
                or np.any(self.q <= 0)):
            raise ValueError("finite inputs and positive metric/boundary required")
        self.target = np.array([int(np.flatnonzero(self.w == y)[0]) for y in self.y])
        self.frozen = np.ones(vocab, dtype=bool)
        self.frozen[self.w] = False
        self.counts = {"prox_calls": 0, "evaluations": 0, "newton_steps": 0,
                       "backtracking_proposals": 0, "unconverged_prox": 0}

    def evaluate(self, v, multiplier):
        self.counts["evaluations"] += 1
        logits = self.z.copy()
        logits[:, self.w] += v
        shift = np.max(logits, axis=1)
        exps = np.exp(logits - shift[:, None])
        normalizer = np.sum(exps, axis=1)
        pfull = exps / normalizer[:, None]
        loss = shift + np.log(normalizer) - logits[np.arange(len(self.y)), self.y]
        p = pfull[:, self.w]
        g = p.copy()
        g[np.arange(len(self.y)), self.target] -= 1
        energy = float(np.sum(v * v / (2 * self.q[:, None])))
        residual = v / self.q[:, None] + multiplier * g
        return {"loss": float(np.sum(loss)), "energy": energy, "gradient": g,
                "residual": residual, "p": p,
                "p0": np.sum(pfull[:, self.frozen], axis=1),
                "objective": energy + multiplier * float(np.sum(loss))}

    def inverse_product(self, p, p0, multiplier, x):
        tau = multiplier * self.q[:, None]
        t = 1 + tau * p
        denominator = p0 + np.sum(p / t, axis=1)
        if not np.isfinite(denominator).all() or np.any(denominator <= 0):
            raise ArithmeticError("positive Hessian denominator unresolved")
        return self.q[:, None] * (
            x / t + tau * (p / t) *
            (np.sum(p * x / t, axis=1) / denominator)[:, None])

    def prox(self, multiplier, max_inner=64):
        self.counts["prox_calls"] += 1
        v = np.zeros((len(self.q), len(self.w)), dtype=np.float64)
        status = "iteration_budget"
        for _ in range(max_inner):
            value = self.evaluate(v, multiplier)
            if float(np.max(np.abs(value["residual"]))) <= 2e-12:
                status = "residual_small"
                break
            step = -self.inverse_product(value["p"], value["p0"], multiplier,
                                         value["residual"])
            slope = float(np.sum(value["residual"] * step))
            if not math.isfinite(slope) or slope >= 0:
                status = "non_descent"
                break
            accepted = False
            for power in range(24):
                self.counts["backtracking_proposals"] += 1
                scale = 2.0 ** (-power)
                proposed = v + scale * step
                other = self.evaluate(proposed, multiplier)
                if other["objective"] <= value["objective"] + 1e-4 * scale * slope:
                    v = proposed
                    accepted = True
                    self.counts["newton_steps"] += 1
                    break
            if not accepted:
                status = "line_search_resolution"
                break
        value = self.evaluate(v, multiplier)
        if status != "residual_small":
            self.counts["unconverged_prox"] += 1
        value["status"] = status
        return v, value


    def slater(self):
        n = len(self.q)
        beta = self.alpha / (2 * n)
        a = np.zeros((n, len(self.w)))
        for i, target in enumerate(self.y):
            rivals = np.delete(self.z[i], target)
            shift = float(np.max(rivals))
            rival_gap = shift + math.log(float(np.sum(np.exp(rivals - shift)))) - self.z[i, target]
            a[i, self.target[i]] = max(0.0, rival_gap - math.log(math.expm1(beta))) + 1e-8
        return a

    def solve(self, max_outer=40, max_inner=64):
        if not (1 <= max_outer <= 40 and 1 <= max_inner <= 64):
            raise ValueError("iteration budgets may only be reduced")
        anchor = self.slater()
        original, original_value = self.prox(0, max_inner)
        if original_value["loss"] <= self.alpha:
            return {"v": original, "lambda": 0.0, "slater": anchor,
                    "counts": self.counts.copy(), "root_width": 0.0,
                    "proposal_only": True, "final_prox_status": original_value["status"]}
        energy = self.evaluate(anchor, 0)["energy"]
        low, high = 0.0, 4 * energy / self.alpha
        candidate, value = self.prox(high, max_inner)
        if value["loss"] > self.alpha:
            raise ArithmeticError("F64 high endpoint unresolved")
        for _ in range(max_outer):
            middle = (low + high) / 2
            proposed, checked = self.prox(middle, max_inner)
            if checked["loss"] > self.alpha:
                low = middle
            else:
                high, candidate, value = middle, proposed, checked
        gradient = value["gradient"]
        negative_derivative = float(np.sum(gradient * self.inverse_product(
            value["p"], value["p0"], high, gradient)))
        return {"v": candidate, "lambda": high, "slater": anchor,
                "counts": self.counts.copy(), "root_width": high - low,
                "negative_derivative": negative_derivative,
                "proposal_only": True, "final_prox_status": value["status"]}

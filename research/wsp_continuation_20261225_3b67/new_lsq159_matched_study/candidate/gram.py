"""One shared compiled quadratic. No candidate-dependent teacher queries."""
from fractions import Fraction as F
from common import require, write_new, write_json, read
DIM, BLOCKS = 53, 3

class StreamingGram:
    def __init__(self, np, expected_worlds, ridge):
        self.np, self.expected, self.ridge = np, expected_worlds, F(ridge)
        require(type(expected_worlds) is int and expected_worlds > 0 and self.ridge > 0,
                "GRAM_DECLARATION")
        self.G = np.zeros((BLOCKS, DIM, DIM), dtype="<f8")
        self.b = np.zeros((BLOCKS, DIM), dtype="<f8")
        self.c = np.float64(0.)
        self.worlds = self.rows = self.blocks = 0

    def update(self, phi, targets, mask):
        np = self.np
        require(self.worlds < self.expected and phi.ndim == 2 and phi.shape[1] == DIM
                and targets.shape == mask.shape == (len(phi), BLOCKS)
                and np.isfinite(phi).all() and np.all((mask == 0) | (mask == 1)),
                "GRAM_WORLD_SHAPE")
        require(np.isfinite(targets[mask != 0]).all()
                and np.isnan(targets[mask == 0]).all(), "EXACT_LEGAL_TARGET_MASK")
        number = int(mask.sum())
        require(number > 0, "WORLD_HAS_CONTINUATION_TARGETS")
        weight = np.float64(1. / (self.expected * number))
        for a in range(BLOCKS):
            indices = np.flatnonzero(mask[:, a])
            for start in range(0, len(indices), 256):
                idx = indices[start:start+256]
                X, y = phi[idx], targets[idx, a]
                self.G[a] += weight * (X.T @ X)
                self.b[a] += weight * (X.T @ y)
                self.c += weight * (y @ y)
                self.blocks += 1
        self.worlds += 1
        self.rows += number

    def finish(self, out, binding):
        np = self.np
        require(self.worlds == self.expected, "ALL_TRAIN_WORLDS")
        G = np.asarray((self.G + self.G.transpose(0,2,1)) * .5, dtype="<f8")
        for a in range(BLOCKS):
            G[a].flat[::DIM+1] += float(self.ridge)
        require(np.isfinite(G).all() and np.isfinite(self.b).all()
                and np.isfinite(self.c), "COMPILED_QUADRATIC_FINITE")
        require(np.array_equal(G, G.transpose(0,2,1)), "BIT_SYMMETRIC_GRAM")
        from pathlib import Path
        out = Path(out)
        out.mkdir(exist_ok=False)
        files = {
            "G.f64le": write_new(out/"G.f64le", G.tobytes(order="C")),
            "b.f64le": write_new(out/"b.f64le", self.b.tobytes(order="C")),
            "c.f64le": write_new(out/"c.f64le", np.asarray([self.c], dtype="<f8").tobytes()),
        }
        receipt = {
            "schema": "hepta.learned-lsq159.shared-quadratic.v1",
            "shape": [3,53], "G_shape": [3,53,53], "files": files,
            "worlds": self.worlds, "legal_row_action_pairs": self.rows,
            "reduction_blocks": self.blocks, "ridge": str(self.ridge),
            "weight_rule": "one/(TRAIN_world_count * legal_continuation_row_action_pairs_in_this_world)",
            "symmetrized_final_f64_matrix_is_the_fitted_objective": True,
            "selection_and_truth_not_in_fit_inputs": True, "binding": binding,
        }
        write_json(out/"GRAM.json", receipt)
        return receipt

def load_gram(np, root, manifest_pin):
    from pathlib import Path
    import json
    root = Path(root)
    raw = read(root/"GRAM.json", manifest_pin)
    m = json.loads(raw)
    require(m["schema"] == "hepta.learned-lsq159.shared-quadratic.v1"
            and m["shape"] == [3,53] and m["G_shape"] == [3,53,53], "GRAM_MANIFEST")
    r = {k: read(root/k, p) for k,p in m["files"].items()}
    require(set(r) == {"G.f64le", "b.f64le", "c.f64le"}
            and len(r["G.f64le"]) == 67416 and len(r["b.f64le"]) == 1272
            and len(r["c.f64le"]) == 8, "GRAM_EXTENTS")
    G = np.frombuffer(r["G.f64le"], dtype="<f8").reshape(3,53,53)
    b = np.frombuffer(r["b.f64le"], dtype="<f8").reshape(3,53)
    c = np.frombuffer(r["c.f64le"], dtype="<f8")[0]
    require(np.isfinite(G).all() and np.isfinite(b).all() and np.isfinite(c)
            and np.array_equal(G, G.transpose(0,2,1)), "GRAM_NUMERIC_DOMAIN")
    return G, b, float(c), m, raw

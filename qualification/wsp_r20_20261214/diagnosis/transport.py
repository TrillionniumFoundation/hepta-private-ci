"""Archive-to-archive correction under nonorthogonal LoRA coordinate systems."""
import argparse
import json
from experiment import Data, DIGESTS, HERE, Path, fro, metrics, np, parse, read, sha, effective
from score import active_path

T = 1e-5
# Which archive is authorized, source pair per layer, then private chart transform(s).
DESIGNS = [
    ("Y", "YY", "plain"), ("X", "XX", "stretch"), ("Y", "YY", "balanced"),
    ("X", "XX", "rotate"), ("Y", "YY", "mild"), ("X", "XX", "hard"),
    ("Y", "XY", "stretch"), ("Y", "YX", "balanced"), ("Y", "XX", "rotate"),
    ("X", "XY", "plain"), ("X", "YX", "stretch"), ("X", "YY", "mild"),
    ("Y", "XX", "severe"), ("X", "YY", "severe"), ("Y", "YX", "corrupt"),
    ("Y", "XY", "corrupt"), ("X", "XX", "extreme"), ("Y", "YY", "extreme"),
    ("?", "YY", "rotate"), ("?", "XX", "stretch"), ("?", "YX", "balanced"),
    ("?", "XY", "mild"),
]


def transform(mode):
    charts = {
        "plain": ([[1., 0.], [0., 1.]], 1.),
        "stretch": ([[0., 2.**12], [-2.**-12, 0.]], -2.**-10),
        "balanced": ([[3., 2.], [-1., 1.]], 2.5),
        "rotate": ([[.6, -.8], [.8, .6]], -3.),
        "mild": ([[1., 16.], [0., 1.]], -8.),
        "hard": ([[1., 128.], [0., 1.]], 8.),
        "severe": ([[1., 8192.], [0., 1.]], -2.**12),
        "extreme": ([[1., 2.**22], [0., 1.]], -2.**-13),
        "corrupt": ([[1., 1.], [0., 1.]], 2.),
    }
    a, r = charts[mode]
    return {"1": np.array(a), "3": np.array([[r]])}


def anonymous():
    return dict(sorted((sha(f"chart.{8191 * i + 193}".encode())[:6].upper(), design)
                       for i, design in enumerate(DESIGNS)))


def chart(obj, mode):
    out = {}
    for num, tr in transform(mode).items():
        a, b = num + ".A", num + ".B"
        out[a] = tr @ obj[a]
        out[b] = obj[b] @ np.linalg.inv(tr)
    if mode == "corrupt":
        out["1.A"][1, ::2] *= -1.
    return out


def match_ops(bind, evidence):
    if bind == "?":
        return ["BIND"]
    repair = []
    for key, pair in (("H", evidence[:2]), ("R", evidence[2:4])):
        good = [p for p, d in zip("XY", pair) if d <= T]
        if len(good) != 1:
            return ["REJECT"]
        if good[0] != bind:
            repair.append(key)
    return repair or ["KEEP"]


def basis(a, original):
    # Matrix B is not needed. Recover the gauge from A alone by a row-space solve.
    return np.linalg.lstsq(original.T, a.T, rcond=None)[0].T


def transfer(current, donor, target, layers, method):
    out = {k: a.copy() for k, a in current.items()}
    for layer in layers:
        num = {"H": "1", "R": "3"}[layer]
        a, b = num + ".A", num + ".B"
        if method == "raw_delta":
            out[a] += target[a] - donor[a]
            out[b] += target[b] - donor[b]
        elif method == "refactor":
            out[a], out[b] = target[a], target[b]
        else:
            g = basis(current[a], donor[a])
            if method == "orthogonal":
                u, _, vt = np.linalg.svd(g)
                g = u @ vt
            elif method != "linear":
                raise ValueError(method)
            out[a] += g @ (target[a] - donor[a])
            out[b] += (target[b] - donor[b]) @ np.linalg.inv(g)
    return out


class States:
    def __init__(self, archive):
        self.g = Data(archive)
        f = archive / "WSP12" / "review" / "source" / "parent.safetensors"
        prior, _ = parse(read(f, DIGESTS["parent.safetensors"]))
        self.models = {"X": prior, "Y": {k: self.g.ref[k] for k in prior}}
        self.paths = {key: self.preview(model)[1] for key, model in self.models.items()}

    def preview(self, obj):
        image = bytearray(self.g.raw)
        try:
            for key, matrix in obj.items():
                assert key in {"1.A", "1.B", "3.A", "3.B"}
                image[self.g.spans[key]] = matrix.astype("<f4").tobytes()
            f32, _ = parse(image)
            return {k: f32[k] for k in obj}, self.g.run(image)
        finally:
            for key in obj:
                image[self.g.spans[key]] = self.g.raw[self.g.spans[key]]
            assert image == self.g.raw
            self.g.restored += 1

    def case(self, layout, mode):
        model = {key: self.models[layout[int(key[0] == "3")]][key]
                 for key in self.models["X"]}
        return self.preview(chart(model, mode))

    def evidence(self, data, path):
        values = []
        for layer in (1, 3):
            for ref in self.models.values():
                values.append(metrics(effective(data, layer), effective(ref, layer))[0])
        for layer in ("1", "3"):
            values.append(min(np.hypot(*(metrics(data[layer + k], ref[layer + k])[0]
                                         for k in (".A", ".B"))) for ref in self.models.values()))
        ix = self.g.diag
        for ref in self.paths.values():
            values.append(metrics(path["logits"][ix], ref["logits"][ix])[0])
        return [float(f"{x:.5g}") if abs(x) > 1e-13 else 0. for x in values]

    def evaluate(self, model, path, target):
        ref, ix = self.paths[target], self.g.test
        effective_error = max(metrics(effective(model, layer),
                                      effective(self.models[target], layer))[0] for layer in [1, 3])
        post = {name: metrics(path[name][ix], ref[name][ix])[0]
                for name in ("logits", "q", "adv")}
        switches = int(np.count_nonzero(active_path(self.g, path) != active_path(self.g, ref)))
        return dict(effective=effective_error, held=post, switches=switches,
                    accepted=max(effective_error, *post.values()) <= T and switches == 0)

    def issue(self):
        report = {}
        for code, (pin, layout, mode) in anonymous().items():
            model, path = self.case(layout, mode)
            report[code] = (pin, self.evidence(model, path))
        return report


TASK = """Anonymous version-diagnosis task. You can see only aggregate probes of a historical
two-block PRICE graph with two authentic adapter revisions X and Y. Both revisions are
legitimate. Age, smaller changes or closeness to historical scores never establish authority.
A loaded copy could combine blocks from different revisions, use another LoRA basis, or be damaged.

The assignment is to choose the minimal permitted intervention for each copy. Each layer is
represented by two stored factors (A and B), but computes the product BA. Any invertible
G gives the equivalent representation (GA, B inverse(G)). Transformation and storage in F32
can also introduce genuine drift. dHX compares the loaded first product to X's first product
by ||product-reference||F / ||reference||F. dHY, dRX and dRY do the analogous comparisons
at hidden block H and terminal row R. rawH, rawR report the minimum combined relative factor
distance to either version, independent for each layer. zX and zY are relative full logit
drifts on the same early inputs. Pin is the externally authorized target; ? means it has not
been supplied. The other statistics alone cannot authorize a version.

Return a single JSON array matching table order. Each entry must be {"id":"<id>","ops":[...]}.
BIND alone = missing version authorization, withhold all changes pending evidence.
REJECT alone = an effective block does not uniquely match either known revision within 1e-5.
Never edit only part of such a case. If any block is outside the family, closeness in output
is insufficient. When bound and identified, KEEP alone = both effective blocks already match.
Otherwise choose "H", "R" or both ["H","R"] to migrate only stale blocks into the bound
revision, allowing the runtime to account for the current coordinate basis. Independent
frozen-window verification will still be required before accepting any proposal.
You may not use tools after reading this table. No reading other files or external data.
"""


def render(obs):
    rows = [TASK, "id pin dHX dHY dRX dRY rawH rawR zX zY"]
    rows += [key + " " + pin + " " + " ".join(f"{x:.5g}" for x in ev)
             for key, (pin, ev) in obs.items()]
    return ("\n".join(rows) + "\n").encode()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archive", type=Path)
    data = States(p.parse_args().archive)
    raw = render(data.issue())
    (HERE / "versions.txt").write_bytes(raw)
    print("anonymous version arms", len(DESIGNS), "prompt sha256", sha(raw))

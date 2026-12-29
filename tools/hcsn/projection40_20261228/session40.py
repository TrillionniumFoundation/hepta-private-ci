"""Run the unmodified local Cell on a distinct event40 model and a derived patch."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile

import numpy as np

from ..renewal_evidence_20261228.qualify_hia import build
from ..renewal_evidence_20261228.runtime import Reader
from ..renewal_evidence_20261228.session import Cell, load_policy
from .encoder import External40, HIA, Q, ROLES, SIZES, evaluate, heads, identity, require
from .verify import BASE, OUTPUT, TOL, action, checked, maximum

PINS = {
    "0.1B": ("6d623a9aeaddd90365528cabc99f9b821c67ab13f631019df90f92d043fde466",
             "6cead31b833b818d0c0247d1ca140102e52d95fc96802cad9002289e4db74d29"),
    "0.5B": ("a66469e0f2e1d9c6541998468c599978b3d86cf93362fb45bb81a538e7adbe98",
             "e0d87a921b2521faf7dd2230e9fcb5bd6ad2b2bf52a863127d3201ae78cf5334"),
    "1B":   ("fcf236338da7c222d653f83d42aa30cc5c1a0645f6d6d4ed9c2124169622fe2b",
             "d379cbd4833b6e05b876a7dcb96b5544d00f3bfb4ff2ee850c0b8ec6a64a6330"),
}


class ProjectedModel:
    """Cell-compatible reader for offline comparison. Keep full recurrent state upstream."""
    def __init__(self, body, dll):
        self.body, self.dll = body, dll
        self.encoder = External40(body.cfg.width, body.identity)
        self.base = heads([1.]*4)
        self.identity = identity(["local.event40.session.v1", self.encoder.describe(),
                                  sha256(self.base[0].tobytes()+self.base[1].tobytes()).hexdigest()])
        self.words = None
        self.calls = 0

    def pair(self, name):
        require(name.startswith("heads."), "unsupported head")
        i = ROLES.index(name[6:])
        return tuple(a[4*i:4*i+4]/Q for a in self.base)

    def forward(self, x, states=None):
        h, _, state = self.body.forward(x, states)
        require(h.shape[0] == 1, "single stream")
        z, _ = self.encoder.encode(self.dll, h[0])
        scores = evaluate(z, *self.base)
        self.words = z
        self.calls += 1
        return (z[None]/Q, {r: scores[None, :, j]/Q for j, r in enumerate(ROLES)}, state)


def expect_refusal(cell, fn):
    checkpoint = (cell.cursor, cell.generation, cell.policy, cell.model.calls, id(cell.state))
    try:
        fn()
    except ValueError:
        require(checkpoint == (cell.cursor, cell.generation, cell.policy, cell.model.calls,
                               id(cell.state)), "mutated on refusal")
        return
    raise ValueError("accepted invalid request")


def replay(dll, bundle, root, size, temp):
    pins = json.loads((BASE.parent/"hcsn_evidence_20261228/session"/(size+".json")).read_bytes())
    request, original = [json.loads(checked(bundle/"session"/(size+"-"+suffix+".json"), pin).read_bytes())
                         for suffix, pin in zip(("request", "trace"), PINS[size])]
    events = np.asarray(request["events"])
    source = request["source"]
    require(source == pins["source"] and request["manifest_sha256"] == pins["parent"]
            and events.shape == (24, 16) and len(original) == 3, "request changed")
    raw_patch = checked(bundle/"transfer"/size/"sequential.npz", pins["patch"])
    with Reader(root/size) as body:
        require(body.identity == pins["parent"], "full-width parent")
        full_policy = load_policy(body, raw_patch, pins["patch"])
        with np.load(raw_patch, allow_pickle=False) as f:
            prices = f["prices"].copy()
            require(prices.tolist() == [.5, 1.5, 1.25, .75], "unexpected policy")
        model = ProjectedModel(body, dll)
        require(model.identity != body.identity, "identity reuse")
        cell = Cell(model, model.identity, source)
        patch = temp/(size+".npz")
        amended = heads(prices)
        rows = amended[0].reshape(len(ROLES), 4, 40)/Q
        np.savez(patch, parent=np.array(model.identity), prices=prices,
                 ACT=rows[ROLES.index("ACT")], CTRL=rows[ROLES.index("CTRL")])
        digest = sha256(patch.read_bytes()).hexdigest()
        segments = []
        for gen, (start, stop) in enumerate(((0, 6), (6, 18), (18, 24))):
            if gen == 1:
                expect_refusal(cell, lambda: cell.adopt(0, raw_patch, pins["patch"]))
                expect_refusal(cell, lambda: cell.adopt(0, patch, pins["patch"]))
                cell.adopt(0, patch, digest)
                expect_refusal(cell, lambda: cell.run(events[6:7], source, 6, 0))
            elif gen == 2:
                expect_refusal(cell, lambda: cell.adopt(0))
                cell.adopt(1)
            current = cell.run(events[start:stop], source, start, gen)
            ref = original[gen]
            require(current["generation"] == ref["generation"] == gen and
                    current["policy"] == (digest if gen == 1 else "base") and
                    ref["policy"] == (pins["patch"] if gen == 1 else "base") and
                    current["model"] == model.identity and ref["model"] == body.identity and
                    current["next"] == ref["next"] == stop, "version mismatch")
            # Original Cell recomputes only patched rows via floating-point linear().
            # Check its output against the integer kernel, including signed division.
            actual = np.stack([current["signals"][k] for k in ROLES], axis=1)
            old = np.stack([ref["signals"][k] for k in ROLES], axis=1)
            numerical = evaluate(model.words, *(amended if gen == 1 else model.base))/Q
            delta = maximum(actual-numerical)
            require(delta < 1/Q and maximum(actual-old) <= TOL, "head error")
            legal = events[start:stop, 12:16].astype(bool)
            candidates = legal & (numerical[:, ROLES.index("VERIFY")] > 0)
            picked = action(numerical[:, ROLES.index("ACT")], candidates)[0]
            require(current["proposal"] == ref["proposal"] == picked.tolist(), "selection changed")
            base = evaluate(model.words, *model.base)/Q
            base_action = action(base[:, ROLES.index("ACT")], candidates)[0]
            changed = int((base_action != picked).sum())
            require(changed == (pins["changed"] if gen == 1 else 0), "unexpected edit effect")
            segments.append(dict(generation=gen, start=start, stop=stop, proposals=picked.tolist(),
                                 changed_from_base=changed, vs_q24_max=delta,
                                 vs_full_trace_max=maximum(actual-old)))
        require(model.calls == 3 and body.used == set(body.tensors) and not cell.heads and
                cell.generation == 2 and cell.cursor == 24 and set(full_policy) == {"ACT", "CTRL"},
                "incomplete replay")
        return dict(parent=body.identity, profile=model.identity, derived_patch=digest,
                    original_patch=pins["patch"], request_sha256=PINS[size][0],
                    trace_sha256=PINS[size][1], physical_body_calls=model.calls,
                    native_projection_dots=24*40, rejected_without_mutation=4,
                    external_actions=0, segments=segments)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bundle", type=Path)
    p.add_argument("models", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        libs, info = build(temp)
        require(info["q24_dot"]["artifact_sha256"] == HIA, "compiled HIA mismatch")
        reports = {s: replay(libs["q24_dot"], args.bundle, args.models, s, Path(temp)) for s in SIZES}
        out = json.dumps(reports, indent=2, sort_keys=True, allow_nan=False)+"\n"
        if args.check:
            require(out == (OUTPUT/"SESSION.json").read_text(), "session report differs")
            print("Matched three actual Cell sessions")
        else:
            print(out, end="")

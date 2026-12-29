"""Qualify the research event40 encoder on two pinned, already examined replays."""
import argparse
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import tempfile

import numpy as np

from ..owner_check_20261228.materialize import BASE, PINS
from ..renewal_evidence_20261228.qualify_hia import build
from .encoder import (Q, ROLES, HIA, SIZES, External40, bounded, c, coefficients, evaluate, heads,
                      identity, legacy_digest, nearest, quantize, require, truncate)

OUTPUT = Path(__file__).resolve().parents[3]/"research/hcsn_projection40_20261228"
ORIGINAL = json.loads((BASE.parent/"hcsn_evidence_20261228/cell/RESULTS.json").read_bytes())["runs"]
EDIT = ("CTRL", "ACT")
TARGETS = ROLES + ("fee_CTRL", "fee_ACT")
TOL = 2e-5
ACTIONS = ("hold", "lane1", "lane2", "lane3", "lane4")


def checked(path, expected):
    require(sha256(path.read_bytes()).hexdigest() == expected, f"file identity {path}")
    return path


def load(bundle, folder):
    return checked(bundle/folder, PINS["bundle"][folder])


def inputs(bundle, size, captures):
    d = SIZES[size]
    manifest = f"packed/{size}/manifest.json"
    parent = PINS["bundle"][manifest]
    load(bundle, manifest)
    with np.load(load(bundle, f"packed/{size}/factors.npz"), allow_pickle=False) as f:
        basis = f["basis"][:, :40]
        np.testing.assert_allclose(basis.T, coefficients(d)*(np.sqrt(d)/8), rtol=0, atol=1e-15)
        w = [f["heads."+r+".weight"] for r in ROLES]
        b = [f["heads."+r.split("_")[-1]+".bias"] for r in TARGETS]
    stored = {}
    if captures is None:
        path = f"bridge/{size}.npz"
        with np.load(load(bundle, path), allow_pickle=False) as f:
            require(f["identity"].item() == parent, "bridge parent")
            h, allowed = f["keys"], f["allowed"]
            stored = {k: f[k] for k in TARGETS}
        with np.load(load(bundle, f"corrected/{size}/patch.npz"), allow_pickle=False) as f:
            require(f["parent"].item() == parent, "patch parent")
            w.extend(f["fee_"+r] for r in EDIT)
        prices, source, length = [1.5]*4, PINS["bundle"][path], 1
        require(h.shape == (10, d), "bridge shape")
    else:
        pinned = ORIGINAL[size]["consumer"]["capture"]
        require(pinned["parent"] == parent, "capture parent")
        source = pinned["capture_sha256"]
        path = checked(captures/size/"capture.npz", source)
        with np.load(path, allow_pickle=False) as f:
            for i, r in enumerate(ROLES):
                require(np.array_equal(w[i], f[r+"_w"]) and np.array_equal(b[i], f[r+"_b"]),
                        "capture base weights")
                stored[r] = f[r].reshape(-1, 4)
            w.extend(f["edit_"+r] for r in EDIT)
            prices = f["prices"].tolist()
            require(prices == [.5, 1.5, 1.25, .75], "capture prices")
            require(f["hidden"].shape == (11, 24, d), "capture shape")
            h = f["hidden"].reshape(-1, d)
            allowed = f["x"][:, :, 12:16].reshape(-1, 4)
            require(np.isin(allowed, [0, 1]).all(), "eligibility bits")
            allowed, length = allowed.astype(bool), 24
    require(allowed.dtype == bool and allowed.shape == (len(h), 4), "eligibility mask")
    return (External40(d, parent), source, h, allowed, prices, np.vstack(w), np.concatenate(b),
            stored, length)


def action(logits, allowed):
    legal = np.column_stack([np.zeros(len(allowed)), np.where(allowed, logits, -np.inf)])
    rank = np.sort(legal, axis=1)
    return np.argmax(legal, axis=1), rank[:, -1]-rank[:, -2]


def head_bank(prices):
    w0, b0 = heads([1.]*4)
    w1, b1 = heads(prices)
    take = np.array([r in EDIT for r in ROLES]).repeat(4)
    require(np.array_equal(w0[~take], w1[~take]) and np.array_equal(b0, b1), "protected bank")
    return np.vstack([w0, w1[take]]), np.concatenate([b0, b1[take]])


def readouts(x, prices):
    baseline = evaluate(x, *heads([1.]*4))
    edited = evaluate(x, *heads(prices))
    keep = [ROLES.index(r) for r in ROLES if r not in EDIT]
    change = [ROLES.index(r) for r in EDIT]
    require(np.array_equal(baseline[:, keep], edited[:, keep]), "protected rows")
    require(np.array_equal(evaluate(x, *heads([1.]*4)), baseline), "rollback")
    return np.concatenate((baseline, edited[:, change]), axis=1)


def consume(encoder, descriptor, x, scores, allowed, prices, length):
    """Only local, advisory contract calls. No deployment identities or calibration."""
    for version, k in enumerate(("ACT", "fee_ACT"), 1):
        port = encoder.downstream(descriptor, version)
        policy = heads([1.]*4 if version == 1 else prices)
        head_id = sha256(policy[0].tobytes()+policy[1].tobytes()).hexdigest()
        head = c.HeadBinding("ACT", c.CellRole.ActionProposal, port, head_id, identity("fees"),
                             ACTIONS, 0)
        for row, words in enumerate(x):
            if row % length == 0:
                clock = c.EventClock()
                scope = c.EventScope("local", "probe", identity("local-only"), f"stream{row//length}")
            seq = row % length+1
            event = c.EventEnvelope(scope, port, seq, seq, seq+1, identity(["local", row]),
                                    sha256(words.tobytes()).hexdigest(), identity("offline"))
            clock.commit(event)
            shared = c.export_shared_readout(event, (words/Q).tolist(), ROLES)
            require(all(shared.for_cell(r) == tuple(words.tolist()) for r in ROLES), "wrong sharing")
            rep = c.export_representation((scores[row, 0]/Q).tolist(), (scores[row, 2]/Q).tolist())
            require(rep.drive_q24 == tuple(scores[row, 0]) and
                    rep.prediction_q24 == tuple(scores[row, 2]), "representation")
            candidates = [c.Candidate(a, "action", ok) for a, ok in zip(
                ACTIONS, [True, *allowed[row].tolist()])]
            candidates.append(c.Candidate("defer", "abstain", True))
            logits = scores[row, TARGETS.index(k)]
            answer = c.export_cell_head(head, port, [0., *(logits/Q).tolist()], 0., 1., candidates)
            require(answer.status == "abstain" and answer.reason == "no_calibration_artifact"
                    and answer.authority == "advisory_only" and answer.selected_candidate == "defer"
                    and answer.action_logits_q24 == (0, *logits), "unexpected advisory result")


def maximum(a):
    return float(np.max(np.abs(a)))


def certify(h, coeff, original, small):
    """Real-arithmetic envelope against exact affine evaluation of stored F32 tensors."""
    w, b = original
    m, bias = small
    p = quantize(coeff)/Q
    exact_weight = (m/Q) @ p
    # h rounding, projection rounding, head truncation, observed F32 parameter residual.
    e = (np.abs(exact_weight).sum(1) + np.abs(m/Q).sum(1))/(2*Q) + 1/Q
    residual = w-exact_weight
    e += np.abs(b-bias/Q)
    coarse = e+np.abs(residual).sum(1)*maximum(h)
    # The Cauchy bound needs only ||h||_2 at inference time once row norms are pinned.
    local = e + np.outer(np.linalg.norm(h.astype(float), axis=1), np.linalg.norm(residual, axis=1))
    return coarse.reshape(-1, 4), local.reshape(len(h), -1, 4)


def boundary_probe(coef, w, b):
    """Deterministic cancellation controls, separate from captured hidden states."""
    d = coef.shape[1]
    offsets = np.arange(-20, 21)/1e7
    h = np.vstack([((.5+offsets[:, None])*coef[8+j]+coef[12+j])*d/64
                   for j in range(4)]).astype(np.float32)
    allowed = np.eye(4, dtype=bool).repeat(len(offsets), axis=0)
    hq, p = quantize(h), quantize(coef)
    bounded(hq, p)
    x = nearest(hq @ p.T)
    y = evaluate(x, *heads([1.]*4))[:, ROLES.index("ACT")]/Q
    selected, gaps = action(y, allowed)
    wq, bq = quantize(w), quantize(b)
    bounded(hq, wq, bq)
    full = truncate(hq @ wq.T + bq*Q)/Q
    exact = h.astype(float) @ w.astype(float).T+b
    oracle = action(exact, allowed)[0]
    other = action(full, allowed)[0]
    m, bias = heads([1.]*4)
    _, local = certify(h, coef, (w, b), (m[20:24], bias[20:24]))
    accept = gaps > 2*local[:, 0].max(1)+2e-12
    require((abs(exact-y) <= local[:, 0]+1e-12).all(), "cancellation bounds")
    require((selected[accept] == oracle[accept]).all(), "unsafe numerical certification")
    require(((selected != oracle) & (other == oracle)).any(), "missing near-tie failure")
    return dict(synthetic_rows=len(h), changed_vs_exact=int((selected != oracle).sum()),
                changed_vs_full_q24=int((selected != other).sum()),
                exact_and_full_agree_but_compact_differs=int(((selected != oracle) &
                                                             (other == oracle)).sum()),
                margin_rejections=int((~accept).sum()), unsafe_certifications=0)




def qualify(dll, bundle, size, captures):
    enc, pin, h, allowed, prices, w, b, stored, length = inputs(bundle, size, captures)
    desc = enc.describe()
    coef = coefficients(enc.width)
    # Check the original source-width limit independently of the 40-wide output path.
    try:
        legacy_digest(desc["source_pins"], quantize(coef), np.zeros(40, "<i8"))
        fits = True
    except ValueError as e:
        require(str(e) == "V1 width or bias", "unexpected width error")
        fits = False
    require(fits == desc["direct_v1_width_fit"], "wrong direct V1 claim")
    x, bound = enc.encode(dll, h)
    require(np.array_equal(x, (x @ (np.eye(40, dtype="<i8")*Q).T)//Q), "V1 identity path")
    z = h.astype(float) @ coef.T
    require(maximum(x/Q-z) <= TOL, "feature drift")
    y = readouts(x, prices)
    consume(enc, desc, x, y, allowed, prices, length)
    hq, wq, bq = quantize(h), quantize(w), quantize(b)
    full_bound = bounded(hq, wq, bq)
    # Signed Q48 affine including the bias before division.
    raw = (hq @ wq.T + bq*Q).reshape(len(h), len(TARGETS), 4)
    full = truncate(raw)
    f32 = np.stack([h @ m.T + v for m, v in zip(w.reshape(-1, 4, enc.width), b.reshape(-1, 4))],
                   axis=1)
    exact = (h.astype(float) @ w.astype(float).T + b).reshape(y.shape)
    k_verify = ROLES.index("VERIFY")
    for verification in (y, full, exact, f32, raw):
        require(np.array_equal(verification[:, k_verify] > 0, allowed), "eligibility disagreement")
    gate, local = certify(h, coef, (w, b), head_bank(prices))
    require((abs(y/Q-exact) <= np.minimum(local, gate[None])+1e-12).all(),
            "quantization envelope")
    errors, votes, choices = {}, {}, []
    for j, r in enumerate(TARGETS):
        if captures is None:
            require(np.array_equal(stored[r], raw[:, j]/(Q**2)), "bridge Q48 reproduction")
        elif r in stored:
            require(maximum(stored[r].astype(float)-f32[:, j]) <= TOL, "capture F32 reference")
            f32[:, j] = stored[r]
        small = y[:, j]/Q
        err = dict(vs_f32=maximum(small-f32[:, j]), vs_full_q24=maximum(small-full[:, j]/Q),
                   vs_exact_affine=maximum(small-exact[:, j]))
        require(max(err.values()) <= TOL, "head drift "+r)
        errors[r] = dict(**err, coarse_envelope=maximum(gate[j]), l2_envelope=maximum(local[:, j]))
        if r in ("ACT", "fee_ACT"):
            winner, margin = action(small, allowed)
            require(np.array_equal(winner, action(exact[:, j], allowed)[0]), "affine disagreement")
            finite = margin[np.isfinite(margin)]
            for comparison in (small, full[:, j], f32[:, j], raw[:, j], stored.get(r, small)):
                require(np.array_equal(winner, action(comparison, allowed)[0]), "action mismatch")
            votes[r] = dict(agree=len(winner), hold=int((winner == 0).sum()),
                            no_legal_lane=int((~allowed.any(1)).sum()),
                            min_finite_gap=float(finite.min()) if len(finite) else None,
                            gap_over_twice_coarse_bound=int((margin > 2*maximum(gate[j])+2e-12).sum()),
                            gap_over_twice_l2_bound=int((margin > 2*local[:, j].max(1)+2e-12).sum()),
                            ordered_choices_sha256=identity(winner.tolist()))
            choices.append(winner)
    controls = boundary_probe(coef, w[20:24], b[20:24]) if captures is None else None
    return dict(descriptor=desc, source_sha256=pin, positions=len(h), prices=prices,
                separate_near_tie_control=controls,
                native_hia_projection_dots=int(x.size), native_integer_mismatches=0,
                max_abs_hidden=maximum(h), max_abs_feature=maximum(x/Q),
                projection_accumulator_bound=bound, full_head_accumulator_bound=full_bound,
                feature_sha256=sha256(x.tobytes()).hexdigest(), feature_max_error=maximum(x/Q-z),
                scores_sha256=sha256(y.tobytes()).hexdigest(), score_count=int(y.size),
                head_errors=errors, actions=votes, changed_choices=int((choices[0] != choices[1]).sum()),
                protected_or_rollback_changes=0, shared_reads=len(h)*2*len(ROLES),
                advisory_abstentions=len(h)*2, issued_external_actions=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--dot", type=Path)
    parser.add_argument("--captures", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    consumer = ORIGINAL["0.1B"]["consumer"]["consumer_sha256"]
    checked(Path(c.__file__), consumer)
    with tempfile.TemporaryDirectory() as tmp:
        if args.dot:
            dll = ct.CDLL(str(checked(args.dot, HIA).resolve()))
        else:
            native, info = build(tmp)
            require(info["q24_dot"]["artifact_sha256"] == HIA, "compiled ELF differs")
            dll = native["q24_dot"]
        replay = "CAPTURE" if args.captures else "BRIDGE"
        runs = {s: qualify(dll, args.bundle, s, args.captures) for s in SIZES}
        report = dict(replay=replay, q24_dot_sha256=HIA, consumer_sha256=consumer,
                      absolute_tolerance=TOL, runs=runs)
        raw = json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+"\n"
        if args.check:
            require(raw == (OUTPUT/(replay+".json")).read_text(), "stored report differs")
            print(replay, "matched", sum(r["native_hia_projection_dots"] for r in runs.values()),
                  "HIA projections")
        else:
            print(raw, end="")


if __name__ == "__main__":
    main()

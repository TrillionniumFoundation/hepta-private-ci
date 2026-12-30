"""Post hoc graph-field audit and fixed-point replay on the frozen optical child."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys

sys.dont_write_bytecode = True
import numpy as np
from scipy.sparse import csr_matrix
from fixed import Q, H, D, HERE, consumer, quant
OPT = HERE.parent/"optical"
sys.path.insert(0, str(OPT))
import decode
import transfer
from stem import fingerprint

PIN = dict(lock="e161432a46845c6e7cc24174ca5d928d30af1b86e549526864a8189c253231c1",
           results="fcb27b2e8b0e8f6c151f525121d66ff9bb826596ae4e5daf380856c1b78cb9b6")
F = 1 << 64


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def pin():
    assert sha(OPT/"LOCK.json") == PIN["lock"] and sha(OPT/"RESULTS.json") == PIN["results"]
    assert transfer.identity() == json.loads((OPT/"LOCK.json").read_text())
    return json.loads((OPT/"RESULTS.json").read_text())


def load(data, heads, child, report):
    raw = [(data/name).read_bytes() for name in ("optdigits.tra","optdigits.tes")]
    assert [decode.digest(d) for d in raw] == report["data_sha256"]
    field = (child/"field.f32").read_bytes()
    published = report["fields"]["literal_clock"]
    assert decode.digest(field) == published["field_sha256"]
    with np.load(child/"optical.npz", allow_pickle=False) as saved:
        x, c, y, v = (saved[k] for k in ("keys", "prototypes", "ids", "field"))
    assert x.shape==(3823,D) and c.shape==(1620,D) and y.shape==(1620,) and v.shape==(3823,10)
    assert fingerprint(x,c,y) == published["key_fingerprint"]
    assert v.dtype==np.dtype("<f4") and v.tobytes()==field
    assert (v>=0).all() and (v<=1).all()
    head = decode.PenHead.load(heads/"paired_literal.npz")
    assert head.digest()==json.loads((HERE.parent/"PEN_LOCK.json").read_bytes())["heads"]["paired"]["authored"]
    xy, diagnostic = decode.recover(head)
    raster, ids = decode.rasterize(xy, head.labels)
    assert np.array_equal(y,ids) and diagnostic["clipped"]==0
    assert np.array_equal(transfer.embed(raster, "clock"), c)
    assert np.array_equal(transfer.embed(transfer.sensor(raw[0], 3823), "clock"), x)
    a = transfer.embed(transfer.sensor(raw[1], 1797), "clock")
    for z in (a,x,c):
        assert abs(np.linalg.norm(z, axis=1)-1).max() < 1e-12
    return raw, x, c, y, v.astype(float), a


def stable_top13(s):
    # No negation/sorting of the entire row. Include ties at the cutoff by first index.
    out = np.empty((len(s),13), np.int32)
    for i, row in enumerate(s):
        limit = np.partition(row, -13)[-13]
        candidates = np.flatnonzero(row >= limit)
        out[i] = candidates[np.argsort(-row[candidates], kind="stable")[:13]]
    return out


def compare_order(s, q, ids, chosen):
    v = np.take_along_axis(s, ids, axis=1)
    k = np.take_along_axis(q, chosen, axis=1)
    gap = v[:,11]-v[:,12]
    eq = k[:,11]==k[:,12]
    replaced = (np.sort(ids[:,:12],1)!=np.sort(chosen[:,:12],1)).any(1)
    reordered = (ids[:,:12]!=chosen[:,:12]).any(1)
    return dict(min_12_13_gap=float(gap.min()), f64_cut_ties=int((gap==0).sum()), q24_cut_ties=int(eq.sum()),
                changed_set=int(replaced.sum()), changed_order_or_set=int(reordered.sum()),
                changed_set_indices=np.flatnonzero(replaced).tolist())


def field_residual(table, b, weights, ids, denom):
    # Exact integer computation with frozen binary64 edge and source samples.
    # Each directed edge contributes a symmetric difference. No cancellation by rounding.
    assert np.array_equal(table*denom, np.rint(table*denom))
    assert table.min()>=0 and table.max()<=1 and len(table)==len(ids)==len(weights)
    values = np.rint(table*denom).astype(np.int64).tolist()
    residue = [[24*(F*v-denom*round(F*float(q))) for v,q in zip(vrow, brow)]
               for vrow,brow in zip(values,b)]
    degree = [0]*len(values)
    for i, row in enumerate(ids.tolist()):
        for j,w in zip(row, weights[i]):
            degree[i] += 1
            degree[j] += 1
            e = 5*round(F*float(w))
            for k in range(10):
                d = e*(values[i][k]-values[j][k])
                residue[i][k] += d
                residue[j][k] -= d
    # Include one half unit each for rounded b and every incident edge coefficient.
    top = max(2*max(map(abs,row))+(24+5*d)*denom for row,d in zip(residue,degree))
    bottom = 48*F*denom
    bound = Fraction(top, bottom)
    return bound, dict(upper_numerator=top, upper_denominator=bottom,
                       max_degree_with_multiplicity=max(degree), upper=float(np.nextafter(float(bound), np.inf)))


def establish(cpu, x, c, y, v):
    b = transfer.probability(transfer.scores(x,c,y))
    assert b.min()>=0 and b.max()<=1
    s = x@x.T
    np.fill_diagonal(s, -np.inf)
    ids = stable_top13(s)
    q = cpu.dot(x,x)
    np.fill_diagonal(q, -(1<<53))
    qids = stable_top13(q)
    topology = compare_order(s,q,ids,qids)
    ids = ids[:,:12]
    w = np.exp((np.take_along_axis(s, ids, axis=1)-1)/.04)
    del q, s, qids
    # Independent row-Jacobi iterations for the frozen directed edge list.
    directed = csr_matrix((w.ravel()*5/24, (np.repeat(np.arange(len(x)),12), ids.ravel())),
                          shape=(len(x),len(x)))
    adjacency = directed+directed.T
    diag = 1+np.asarray(adjacency.sum(1))
    state = b.copy()
    for step in range(1, 5001):
        state = (b+adjacency@state)/diag
        residual = float(abs(diag*state-adjacency@state-b).max())
        if residual < 1.e-13:
            break
    assert residual < 1.e-13
    ref, f32 = field_residual(v,b,w,ids,1<<48)
    rounded = quant(v)/Q
    raw, q24 = field_residual(rounded,b,w,ids,Q)
    rho = min(raw,ref+Fraction(1,2*Q))
    assert abs(state-v).max() < float(ref)+5e-13
    assert abs(state-rounded).max() < float(rho)+5e-13
    return b, rho, dict(topology=topology, f32=f32, q24=q24,
                        field_error_used=float(np.nextafter(float(rho),np.inf)),
                        seed_row_sum_max_error=float(abs(b.sum(1)-1).max()),
                        f32_row_sum_max_error=float(abs(v.sum(1)-1).max()),
                        q24_row_sum_max_error=float(abs(rounded.sum(1)-1).max()),
                        jacobi=dict(iterations=step, max_residual=residual,
                                    contraction=float((1-1/diag).max()), f32_linf=float(abs(state-v).max()),
                                    q24_linf=float(abs(state-rounded).max()),
                                    rounded_f32_disagreements=int((state.astype("<f4")!=v).sum())))


def rigorous(sx, sc, ids, ix, ref, real_pred, result, graph_error):
    # Scores relative to the frozen binary64 cosine arrays. A dot divided by Q^2 is exact.
    dx = np.nextafter(np.max(np.abs(sx[0]-sx[1]/Q**2),axis=1), np.inf)
    dc = np.nextafter(np.max(np.abs(sc[0]-sc[1]/Q**2),axis=1), np.inf)
    eligible = (np.sort(ids[:,:12],1)==np.sort(ix[:,:12],1)).all(1)
    certified = direct = guaranteed_order = 0
    residual_max, margin_min = Fraction(0), Fraction(2)
    worst_bound = Fraction(0)
    for i, z in enumerate(result.tolist()):
        ranking = sorted(range(10), key=lambda j:(-z[j],j))
        winner, runner = ranking[:2]
        margin = Fraction(z[winner]-z[runner], 4*Q*Q)
        margin_min = min(margin_min, margin)
        # Supremum difference to the *actual* frozen F64 score vector via exact rationals.
        discrepancy = max(abs(Fraction(v,4*Q*Q)-Fraction(float(t))) for v,t in zip(z,ref[i]))
        residual_max = max(residual_max, discrepancy)
        direct += int(margin > 2*discrepancy)
        e_x, e_c = Fraction(float(dx[i])), Fraction(float(dc[i]))
        gap = Fraction(float(sx[0][i,ids[i,11]]))-Fraction(float(sx[0][i,ids[i,12]]))
        guaranteed_order += int(gap>2*e_x)
        factor_noise = Fraction(50,H)
        # Conditional bound against exact real arithmetic from the same frozen scores.
        prototype = 25*e_c/2 + Fraction(1,2*Q)+2*10*factor_noise
        local = 25*e_x/2 + Fraction(12,2*Q)+2*12*factor_noise+graph_error
        total = (prototype+3*local)/4
        worst_bound = max(worst_bound, total)
        certified += int(eligible[i] and margin>2*total)
        if margin > 2*discrepancy:
            assert winner == real_pred[i]
    return dict(rows=len(result), exact_comparison_to_released_scores=direct,
                graph_and_analytic_softmax=certified,
                membership_certified_by_dot_gap=guaranteed_order, same_membership=int(eligible.sum()),
                least_q24_winner_margin=float(margin_min),
                max_abs_observed_upper=float(np.nextafter(float(residual_max),np.inf)),
                worst_conditional_error_upper=float(np.nextafter(float(worst_bound),np.inf)),
                max_dot_errors_upper=[float(dx.max()),float(dc.max())])


def predictions(cpu, a, x, c, y, b, v, rho):
    _, _, ref = transfer.readout(a,c,y,x,b,v)
    real_pred = ref.argmax(1)
    qx, qc, ids, seed, mix, z, pred = cpu.scores(a,x,c,y,v)
    fx, fc = a@x.T, a@c.T
    original = stable_top13(fx)
    assert np.array_equal(ids, stable_top13(qx))
    top = compare_order(fx,qx,original,ids)
    cert = rigorous((fx,qx),(fc,qc),original,ids,ref,real_pred,z,rho)
    outcome = dict(order=top, certificate=cert,
                   seed_mass_max_error_units=int(abs(seed.sum(1)-Q).max()),
                   coefficient_mass_max_error_units=int(abs(mix.sum(1)-Q).max()),
                   f64_final_ties=int(((ref==ref.max(1)[:,None]).sum(1)>1).sum()),
                   q24_final_ties=int(((z==z.max(1)[:,None]).sum(1)>1).sum()),
                   repeated_prototypes=int(len(c)-len(np.unique(c,axis=0))),
                   q24_scores_sha256=decode.digest(z.astype("<i8").tobytes()),
                   changed_indices=np.flatnonzero(pred!=real_pred).tolist())
    return real_pred, pred, outcome


def run(data, heads, child):
    report = pin()
    raw, x, c, y, v, a = load(data, heads, child, report)
    with consumer(json.loads((HERE/"EXP_Q56.json").read_text())) as cpu:
        b, rho, graph = establish(cpu,x,c,y,v)
        truth, pred, record = predictions(cpu,a,x,c,y,b,v,rho)
    expected = report["arms"]["literal_clock_graph"]
    assert decode.digest(truth.astype("u1").tobytes()) == expected["predictions"]
    target = transfer.labels(raw[1], len(a))
    assert int((truth==target).sum()) == expected["correct"]
    return dict(scope="Frozen literal_clock_graph diagnostic", field=graph, readout=record,
                f64_correct=int((truth==target).sum()), q24_correct=int((pred==target).sum()),
                f64_predictions=expected["predictions"], q24_predictions=decode.digest(pred.astype("u1").tobytes()),
                identity=transfer.identity(), platform=platform.machine(),
                compiler=subprocess.check_output(["c++","--version"], text=True).splitlines()[0],
                pins=PIN, field_sha256=sha(child/"field.f32"),
                sources={p:sha(HERE/p) for p in ["verify.py","fixed.py","consumer.cpp","EXP_Q56.json","PROTOCOL_ZH.md"]})


def args():
    parser = argparse.ArgumentParser()
    for key in ("data","heads","child"):
        parser.add_argument(key,type=Path)
    return vars(parser.parse_args())


if __name__ == "__main__":
    print(json.dumps(run(**args()), sort_keys=True, indent=2, allow_nan=False))

"""Independent NumPy/stdlib scoring of saved nodes and images; no model import."""
import math
import numpy as np

Q, EPS = 1 << 52, 2e-13
WIDTHS = (10, 100, 100, 10, 100)
ROUTE_COSTS = (6080, 9568, 14496, 11296, 14496)
COLUMNS = ("ce5", "quality", "macs", "return", "text_correct", "pixel_error")


def need(ok, name):
    if not bool(ok):
        raise ValueError(name)


def array(a, shape, dtype, name):
    need(a.shape == shape and a.dtype == np.dtype(dtype), "array_layout_" + name)
    need(np.isfinite(a).all(), "array_finite_" + name)
    return a


def below(boundary):
    n, d = float(boundary).as_integer_ratio()
    return min(Q, max(0, -((d - 2*Q*n) // (2*d))))


def node(data, prefix, shape):
    p = array(data[prefix + "_probability"], shape, np.float64, prefix)
    need(((p >= 0) & (p <= 1)).all() and (np.abs(p.sum(-1)-1) <= EPS).all(), "node_mass")
    keys = [prefix + "_cdf", prefix + "_counts"]
    present = [k in data for k in keys]
    need(all(present) or not any(present), "partial_node_success_fields")
    if not all(present):
        need(prefix + "_failure_cdf" in data and prefix + "_failure_probability" in data,
             "explicit_failed_node_evidence")
        fp = data[prefix + "_failure_probability"]
        fc = data[prefix + "_failure_cdf"]
        need(fp.shape == fc.shape == (math.prod(shape[:-1]), shape[-1])
             and fp.dtype == fc.dtype == np.float64
             and np.array_equal(fp.view(np.uint64), p.reshape(fp.shape).view(np.uint64)),
             "failure_probability_binding")
        lo = np.concatenate((np.zeros_like(fc[:, :1]), fc[:, :-1]), axis=1)
        good = (np.isfinite(fc).all() and (fc[:, -1] == 1).all()
                and ((fc-lo)[fp > 0] > 0).all() and ((fc-lo)[fp == 0] == 0).all())
        need(not good, "failed_node_must_violate_original_guard")
        return p, None
    cdf = array(data[keys[0]], shape, np.float64, keys[0])
    counts = array(data[keys[1]], shape, np.int64, keys[1])
    lower = np.concatenate((np.zeros_like(cdf[..., :1]), cdf[..., :-1]), -1)
    width = cdf-lower
    need(((cdf >= 0) & (cdf <= 1)).all() and (cdf[..., -1] == 1).all()
         and (width[p > 0] > 0).all() and (width[p == 0] == 0).all(), "saved_cdf_guard")
    endpoints = np.array([[below(x) for x in row] for row in cdf.reshape(-1, shape[-1])], dtype=np.int64)
    expected = np.diff(np.pad(endpoints, ((0, 0), (1, 0))), axis=1).reshape(shape)
    need(np.array_equal(counts, expected) and (counts >= 0).all()
         and (counts.sum(-1) == Q).all() and (counts[p == 0] == 0).all(), "exact_saved_cell_counts")
    return p, counts


def leaf_mass(physical, actor):
    root, text, after_i = physical
    a0, at, ai = actor
    n = len(root)
    first_t = (root*a0[..., 1])[..., None]*text
    first_i = root*a0[..., 2]
    return np.concatenate((root*a0[..., 0], (first_t*at[..., 0]).reshape(n, 100),
        (first_t*at[..., 2]).reshape(n, 100), first_i*ai[..., 0],
        (first_i[..., None]*ai[..., 1, None]*after_i).reshape(n, 100)), axis=1)


def exact_leaf_total(physical, actor):
    p0, pt, pi = [x.tolist() for x in physical]
    a0, at, ai = [x.tolist() for x in actor]
    for r in range(len(p0)):
        numerator = 0
        for i in range(10):
            numerator += p0[r][i]*a0[r][i][0]*Q**2
            numerator += p0[r][i]*a0[r][i][2]*ai[r][i][0]*Q
            for j in range(10):
                numerator += p0[r][i]*a0[r][i][1]*pt[r][i][j]*at[r][i][j][0]
                numerator += p0[r][i]*a0[r][i][1]*pt[r][i][j]*at[r][i][j][2]
                numerator += p0[r][i]*a0[r][i][2]*ai[r][i][1]*pi[r][i][j]
        need(numerator == Q**4, "exact_leaf_total")


def masses(data, arm):
    n = len(data["id"])
    physical = [node(data, "physical_" + k, s) for k, s in
                (("p0", (n, 10)), ("pt", (n, 10, 10)), ("pit", (n, 10, 10)))]
    actors = [node(data, arm + "_actor_" + str(i), s) for i, s in enumerate(
        ((n, 10, 3), (n, 10, 10, 3), (n, 10, 3)))]
    for i, forbidden in ((1, 1), (2, 2)):
        need((actors[i][0][..., forbidden] == 0).all(), "illegal_action_probability")
    rebuilt = leaf_mass([x[0] for x in physical], [x[0] for x in actors])
    p = array(data[arm + "_p_mass"], (n, 320), np.float64, "p")
    error = float(np.abs(p-rebuilt).max())
    need(error <= EPS and (p >= 0).all() and (np.abs(p.sum(-1)-1) <= EPS).all(), "saved_P_law")
    q_valid = all(x[1] is not None for x in physical + actors)
    need((arm + "_q_mass" in data) == q_valid, "explicit_q_availability")
    q, q_error = None, None
    if q_valid:
        exact_leaf_total([x[1] for x in physical], [x[1] for x in actors])
        rebuilt = leaf_mass([x[1].astype(np.float64)/Q for x in physical],
                            [x[1].astype(np.float64)/Q for x in actors])
        q = array(data[arm + "_q_mass"], (n, 320), np.float64, "q")
        q_error = float(np.abs(q-rebuilt).max())
        need(q_error <= EPS and (q >= 0).all() and (np.abs(q.sum(-1)-1) <= EPS).all(), "saved_q_law")
    return p, q, dict(p_reconstruction_error=error, q_reconstruction_error=q_error,
                      q_available=q_valid, cdf_scope="actual exported rounded CDF; not recomputed with another library")


def terminal_quality(data, target, label):
    n = len(label)
    array(target, (n, 64), np.float64, "target")
    array(label, (n,), np.int64, "label")
    need(((target >= 0) & (target <= 1)).all() and ((label >= 0) & (label < 10)).all(), "target_range")
    errors = []
    for name, shape in (("image0", (n, 64)), ("image_i", (n, 10, 64)), ("image_ti", (n, 10, 64))):
        image = array(data[name], shape, np.float64, name)
        need(((image >= 0) & (image <= 1)).all(), "image_range")
        clean = target.reshape((n,) + (1,)*(len(shape)-2) + (64,))
        weight = 1 + 3*clean
        errors.append(((image-clean)**2*weight).sum(-1)/weight.sum(-1))
    e0, ei, eti = errors
    hit = (np.arange(10)[None, :] == label[:, None]).astype(np.float64)
    correct_parts = (hit, np.broadcast_to(hit[:, None, :], (n, 10, 10)),
                     np.broadcast_to(hit[:, None, :], (n, 10, 10)), hit,
                     np.broadcast_to(hit[:, None, :], (n, 10, 10)))
    error_parts = (np.broadcast_to(e0[:, None], (n, 10)),
                   np.broadcast_to(e0[:, None, None], (n, 10, 10)),
                   np.broadcast_to(eti[:, None, :], (n, 10, 10)), ei,
                   np.broadcast_to(ei[:, :, None], (n, 10, 10)))
    correct = np.concatenate([x.reshape(n, -1) for x in correct_parts], axis=1)
    error = np.concatenate([x.reshape(n, -1) for x in error_parts], axis=1)
    quality = correct*(1-error)
    need(quality.shape == (n, 320) and np.isfinite(quality).all(), "joint_quality")
    return quality, correct, error


def metrics(law, quality, correct, error):
    costs = np.repeat(np.array(ROUTE_COSTS, dtype=np.float64), WIDTHS)
    reward = quality - 5e-6*costs[None, :]
    exponent = np.exp(-5*reward)
    rows = []
    for i, mass in enumerate(law):
        def expectation(values):
            return math.fsum(float(p)*float(v) for p, v in zip(mass, values))
        moment = expectation(exponent[i])
        need(moment > 0 and math.isfinite(moment), "positive_exponential_moment")
        rows.append((-math.log(moment)/5, expectation(quality[i]), expectation(costs),
                     expectation(reward[i]), expectation(correct[i]), expectation(error[i])))
    values = np.array(rows, dtype=np.float64)
    need(values.shape == (len(law), len(COLUMNS)) and np.isfinite(values).all(), "metric_finite")
    return values

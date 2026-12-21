"""Fixed saved-forward tangent checks for joint_ndu_bundle.

Independent algebraic JVP formulas in F64, using saved F32 intermediates and
three declared free-block bias directions. This does not perturb a checkpoint,
run an extra model/head/codec forward, or claim exact hard/F32 differentiation.
The separate 640 scalar math.tanh reconstructions are explicitly budgeted.
"""
import math
import struct
import torch
import joint_ndu_bundle as bundle_api

DIRECTIONS = ("flow1_b_e0", "policy_b_e0_minus_e1", "head2_b_all_ones")
ABSOLUTE_TOLERANCE = 2 ** -32
RELATIVE_TOLERANCE = 2 ** -10


def weights(model):
    return {name: value.detach().double() for name, value in model.weights.items()}


def prepare_policy_tanh(bundle, check):
    result = {}
    canonical = sorted(set(bundle.trace["canonical_nodes"].values()))
    bundle_api.need(len(canonical) == 8, "one root plus seven child actors")
    for node in canonical:
        check()
        z = bundle.trace["linear"][("actor:"+str(node), "policy")][1]
        values = [math.tanh(float(x)) for x in z]
        result[node] = torch.tensor(values, dtype=torch.float64)
    return result, 5*len(canonical)


def directional(bundle, packet, anchor, W, direction, policy_tanh, check):
    need = bundle_api.need
    need(direction in DIRECTIONS, "fixed three free-block directions")
    trace = bundle.trace
    calls = dict(matrix_vector=0, numeric_head=0, canonical_flow=0,
                 canonical_policy=0, soft_feedback=0)
    zero16 = torch.zeros(16, dtype=torch.float64)
    draw, dquality, dh, dqc = {}, {}, {0: zero16}, {}

    def linear(prefix, dx):
        check()
        calls["matrix_vector"] += 1
        out = W[prefix+"_w"] @ dx
        if direction == "flow1_b_e0" and prefix == "flow1":
            out = out.clone(); out[0] += 1
        elif direction == "policy_b_e0_minus_e1" and prefix == "policy":
            out = out.clone(); out[0] += 1; out[1] -= 1
        elif direction == "head2_b_all_ones" and prefix == "head2":
            out = out+1
        need(bool(torch.isfinite(out).all()), "finite independent linear tangent")
        return out

    def head(index, mode, dstate, innovation):
        if mode == 0:
            dquality[index] = torch.zeros((), dtype=torch.float64)
            return
        private = trace["linear"][("head:"+str(index), "head"+str(mode))][0].double()
        dprivate = dstate if innovation == 0 else (1-private*private)*dstate
        raw = trace["raw_heads"][index].double()
        delta = (1-raw*raw)*linear("head"+str(mode), dprivate)
        draw[index] = delta
        y = torch.tensor(packet["targets"][mode][1], dtype=torch.float64)
        scale, span = (32767, 65535) if mode == 2 else (127.5, 255)
        sample = raw*scale if mode == 2 else (raw+1)*scale
        dquality[index] = (-2*(sample-y)*scale*delta).mean()/(span*span)
        calls["numeric_head"] += 1

    def actor(node, dstate):
        # Independent real algebra at represented forward intermediates. The
        # numerical Torch softmax/tanh backward may round in F32 differently.
        dx = torch.cat((dstate, torch.zeros(6, dtype=torch.float64)))
        dz = linear("policy", dx)
        p = trace["physical_policy"][node].double()
        dl = 1.5*(1-policy_tanh[node]**2)*dz
        dp = p*(dl-(p*dl).sum())
        total = p.sum()
        dqc[node] = (11/16)*(dp*total-p*dp.sum())/(total*total)
        calls["canonical_policy"] += 1

    for m in range(4):
        head(m, m, zero16, 0)
    actor(0, zero16)
    for n in range(8):
        head(bundle_api.FIRST[n], n//2, zero16, -1 if n%2 == 0 else 1)
    for members, rho in zip(anchor["classes"], trace["rho_groups"]):
        a, representative = members[0]//2, members[0]+1
        observation_delta = torch.zeros(16, dtype=torch.float64)
        if a != 0:
            for n, coefficient in zip(members, rho):
                x = draw[bundle_api.FIRST[n]]
                x = x*(32767/32768) if a == 2 else x
                length = x.numel()
                soft = torch.stack([x[length*k//15:length*(k+1)//15].mean() for k in range(15)]
                                   + [x.new_zeros(())])
                observation_delta = observation_delta+float(bundle_api.fraction(coefficient))*soft
                calls["soft_feedback"] += 1
        first_n = members[0]
        dx = torch.cat((zero16, torch.zeros(5, dtype=torch.float64), observation_delta,
                        torch.zeros(7, dtype=torch.float64)))
        hidden = trace["linear"][("advance:"+str(first_n), "flow2")][0].double()
        hidden_delta = (1-hidden*hidden)*linear("flow1", dx)
        state = trace["states"][representative].double()
        delta = (1-state*state)*linear("flow2", hidden_delta)
        dh[representative] = delta
        calls["canonical_flow"] += 1
        actor(representative, delta)
        for n in members:
            dh[n+1], dqc[n+1] = delta, dqc[representative]
            for m in range(4):
                for j, innovation in enumerate((-1, 1)):
                    head(5+9*n+2*m+j, m, delta, innovation)
    need(calls == dict(matrix_vector=79, numeric_head=57, canonical_flow=7,
                       canonical_policy=8, soft_feedback=6), "complete fixed independent tangent schedule")
    dq = torch.stack([torch.stack([dquality[i] for i in row]) for row in anchor["leaves"]])
    masses = {}
    for family, q in (("continuous_q", trace["qc"]), ("legacy_proxy", trace["qh"])):
        items = [dqc[0][4]]
        for n in range(8):
            a = n//2
            reach, dreach = q[0][a]/2, dqc[0][a]/2
            items.append(dreach*q[n+1][4]+reach*dqc[n+1][4])
            items.extend((dreach*q[n+1][m]+reach*dqc[n+1][m])/2 for m in range(4) for _ in range(2))
        masses[family] = torch.stack(items)
    q = bundle.full_leaf_qualities.detach()
    quality = tuple(float((masses[family]*q[:,m]+mass*dq[:,m]).sum())
                    for m in (1,2,3) for family, mass in
                    (("continuous_q", bundle.continuous_mass.detach()),
                     ("legacy_proxy", bundle.legacy_proxy_mass.detach())))
    masks = (q == q.min(dim=1).values[:,None]).double()
    terminal = dq.sum(dim=1)/8+(masks*dq).sum(dim=1)/(2*masks.sum(dim=1))
    dm = masses["legacy_proxy"]
    edges = torch.stack([dm[i] for group in bundle.graph_groups for i in group]
                        + [dm[0]]+[dm[list(group)].sum() for group in bundle.graph_groups])
    for value in (dq, terminal, edges):
        need(bool(torch.isfinite(value).all()), "finite complete independent tangent")
    return dict(direction=direction, quality=quality, terminal=terminal, raw_weights=edges,
                resource_terminal=torch.zeros(73,dtype=torch.float64), counters=calls)


def project_native(gradients):
    by_name = {name: grad for (name, _), grad in zip(bundle_api.media.SHAPES, gradients)}
    values = (
        float(by_name["flow1_b"][0]),
        float(by_name["policy_b"][0])-float(by_name["policy_b"][1]),
        math.fsum(float(x) for x in by_name["head2_b"].reshape(-1)),
    )
    bundle_api.need(all(math.isfinite(x) for x in values), "finite full native bias projections")
    return values


def compare(actual, reference, label):
    need = bundle_api.need
    need(math.isfinite(actual) and math.isfinite(reference), "finite tangent comparison")
    error = abs(actual-reference)
    bound = ABSOLUTE_TOLERANCE+RELATIVE_TOLERANCE*max(abs(actual),abs(reference))
    record = dict(label=label, native=float(actual).hex(), independent=float(reference).hex(),
                  absolute_error=error.hex(), fixed_tolerance=bound.hex(), passed=error <= bound,
                  rigorous_roundoff_bound=False, hard_or_serialized_derivative_claimed=False)
    return record


def objective_tangent(adjoint, tangent):
    terminal = tangent["resource_terminal"] if adjoint["arm"] == "resource" else tangent["terminal"]
    terms = ((adjoint["terminal"]*terminal).tolist()+
             (adjoint["raw_weights"]*tangent["raw_weights"]).tolist())
    answer = math.fsum(terms)
    bundle_api.need(math.isfinite(answer), "finite two-channel objective tangent")
    return answer


def channel_check(full, terminal, probability):
    """Retain all words in the comparison; no projection-only channel check."""
    comparisons, worst_error, worst_limit, all_pass = 0, 0.0, 0.0, True
    worst_location = None
    for (name, shape), both, head, weight in zip(bundle_api.media.SHAPES, full, terminal, probability):
        need = bundle_api.need
        need(tuple(both.shape) == tuple(head.shape) == tuple(weight.shape) == tuple(shape),
             "all complete channel blocks")
        a, b, c = both.double(), head.double(), weight.double()
        error = (a-b-c).abs()
        bound = ABSOLUTE_TOLERANCE+RELATIVE_TOLERANCE*torch.maximum(a.abs(), (b+c).abs())
        index = int(error.reshape(-1).argmax())
        value = float(error.reshape(-1)[index])
        if worst_location is None or value > worst_error:
            worst_error, worst_limit, worst_location = value, float(bound.reshape(-1)[index]), [name,index]
        all_pass = all_pass and bool((error <= bound).all())
        comparisons += a.numel()
    bundle_api.need(comparisons == 827123, "complete 827123 channel comparisons")
    return dict(parameter_words=comparisons, worst_location=worst_location,
                worst_absolute_error=worst_error.hex(), limit_at_worst=worst_limit.hex(),
                passed=all_pass, tolerance_is_functional_not_a_roundoff_proof=True)


def actor_pullback(bundle, anchor, adjoint):
    """Independent reverse of physical leaf products and BOTH mass channels."""
    wc = adjoint["raw_weights"].detach().tolist()
    need = bundle_api.need
    need(len(wc) == 80, "all public-group and root raw cotangents")
    sensitivity = [0.0]*73
    sensitivity[0] = wc[72]
    cursor = 0
    for group_index, group in enumerate(bundle.graph_groups):
        for leaf in group:
            sensitivity[leaf] = wc[cursor]+wc[73+group_index]
            cursor += 1
    need(cursor == 72, "complete public conditional leaf mass channel")
    q = bundle.trace["qh"]
    physical = {n:[0.0]*5 for n in range(9)}
    physical[0][4] = sensitivity[0]
    for n in range(8):
        action, stop = n//2, 1+9*n
        physical[0][action] += sensitivity[stop]*float(q[n+1][4])/2
        physical[n+1][4] += sensitivity[stop]*float(q[0][action])/2
        for second in range(4):
            for j in range(2):
                leaf = stop+1+2*second+j
                physical[0][action] += sensitivity[leaf]*float(q[n+1][second])/4
                physical[n+1][second] += sensitivity[leaf]*float(q[0][action])/4
    shared = {node:[0.0]*5 for node in bundle.attached_raw_actor}
    for n, values in physical.items():
        node = bundle.trace["canonical_nodes"][n]
        for k in range(5):
            shared[node][k] += values[k]
    result = {}
    for node, s in shared.items():
        raw = [float(x) for x in bundle.trace["physical_policy"][node]]
        total = math.fsum(raw)
        center = math.fsum(p*v/total for p,v in zip(raw,s))
        result[node] = tuple((11/(16*total))*(v-center) for v in s)
        need(all(math.isfinite(x) for x in result[node]),"finite five-coordinate raw policy pullback")
    return result


def compare_actors(bundle, anchor, adjoint, observed):
    expected = actor_pullback(bundle,anchor,adjoint)
    need = bundle_api.need
    need(set(observed) == set(expected) and len(expected) == 8,"same complete canonical actor set")
    rows = []
    for node in sorted(expected):
        for k,(actual,reference) in enumerate(zip(observed[node].tolist(),expected[node])):
            rows.append(compare(actual,reference,["raw_actor",adjoint["arm"],node,k]))
    need(len(rows) == 40,"all actor coordinates")
    return rows

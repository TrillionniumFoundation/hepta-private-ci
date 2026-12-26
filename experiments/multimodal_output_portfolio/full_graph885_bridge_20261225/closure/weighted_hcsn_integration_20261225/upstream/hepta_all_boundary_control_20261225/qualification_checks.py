"""Synthetic all8 directional, shared-path and saturated-real-extension checks."""
import numpy as np
import mpmath as mp

import all_boundary_core as core
import all_boundary_adjoint as adjoint
import all_boundary_static as static
from base_dependencies import fixture, model, q


def loss(parameters, observed, labels, targets, mean):
    return core.evaluate(core.forward(parameters, observed, mean), labels, targets).loss


def directional(parameters, direction, gradient, batch, name, *, route=None):
    observed, labels, targets, mean = batch
    analytic, records = fixture.contraction(gradient, direction), []
    def value(p):
        return loss(p, *batch) if route is None else static.loss_and_grad(p, *batch, route=route)[0]
    for h in fixture.STEPS:
        central = (value(fixture.perturb(parameters, direction, h))-value(fixture.perturb(parameters, direction, -h)))/(2*h)
        error = abs(analytic-central)/(1+abs(analytic)+abs(central))
        records.append({"name": name, "step": h, "analytic": analytic, "central": central, "scaled_error": error})
        if error > 2e-6:
            raise AssertionError("all8 complete directional derivative failed: "+repr(records[-1]))
    return records


def independent_atoms(tree, objective, targets):
    n = len(tree.observed)
    moment, probability_sum = np.zeros(n), np.zeros(n)
    state_error, output_error = 0., 0.
    for path, node in tree.nodes.items():
        initial = q.initial_state(tree.parameters["body"], tree.encoded, tree.parameters["adapter"])
        sequence = [tree.encoded+tree.offsets[a-1] for a in path for _ in range(core.TICKS)]
        trace = q.rollout(tree.parameters["body"], np.stack(sequence) if sequence else tree.encoded,
                          len(sequence), state=initial)
        state_error = max(state_error, float(np.max(np.abs(trace.state(len(sequence)).flat()-node.state.flat()))))
        raw = core.readout(trace.state(len(sequence))) @ tree.parameters["head_w"]+tree.parameters["head_b"]
        output_error = max(output_error, float(np.max(np.abs(raw-node.outputs))))
        token = model.log_softmax(raw[:, :10])[1]
        image = tree.observed.copy()
        image[:, core.MISSING] = q.sigmoid(raw[:, 10:])
        reward = np.broadcast_to((.5*(1-np.mean((image-targets)**2, axis=1))
                                  -core.PRICE*model.work(len(path)))[:, None], token.shape).copy()
        reward[np.arange(n), objective.labels] += .5
        prefix, reach = (), np.ones(n)
        for action in path:
            reach *= tree.nodes[prefix].policy[:, action]
            prefix += (action,)
        joint = (reach*node.policy[:, 0])[:, None]*token
        probability_sum += joint.sum(axis=1)
        moment += np.sum(joint*np.exp(-core.ETA*reward), axis=1)
    error = abs(float(np.log(moment.mean())/core.ETA)-objective.loss)
    if state_error > 2e-12 or output_error > 2e-12 or error > 2e-13 or np.max(np.abs(probability_sum-1)) > 2e-14:
        raise AssertionError("all8 independent physical replay / joint atoms differ")
    return {"state_max_abs": state_error, "output_max_abs": output_error,
            "joint_atom_loss_error": error, "independent_atoms": n*70}


def complete_derivatives(parameters, observed, labels, targets, mean):
    batch = (observed, labels, targets, mean)
    tree = core.forward(parameters, observed, mean)
    objective = core.evaluate(tree, labels, targets)
    gradient, input_bar, diagnostics = adjoint.gradients(tree, objective)
    rng, checks = np.random.default_rng(202612275), []
    for name, value in parameters.items():
        for repetition in range(2):
            direction = fixture.zero_direction(parameters)
            direction[name] = rng.normal(size=value.shape)
            checks += directional(parameters, fixture.normalize(direction), gradient, batch, f"joint/{name}/{repetition}")
    for name, group, index in (("lower_initial_boundary", "body", 68), ("lower_adapter", "adapter", (0, 0))):
        direction = fixture.zero_direction(parameters)
        direction[group][index] = 1.
        checks += directional(parameters, direction, gradient, batch, name)
    for repetition in range(2):
        direction = rng.normal(size=observed.shape)
        direction[:, core.MISSING] = 0.
        direction /= np.linalg.norm(direction)
        analytic = float(np.sum(input_bar*direction))
        for h in fixture.STEPS:
            central = (loss(parameters, observed+h*direction, labels, targets, mean)
                       -loss(parameters, observed-h*direction, labels, targets, mean))/(2*h)
            error = abs(analytic-central)/(1+abs(analytic)+abs(central))
            if error > 2e-6:
                raise AssertionError("visible input derivative failed")
            checks.append({"name": f"visible_input/{repetition}", "step": h,
                           "analytic": analytic, "central": central, "scaled_error": error})
    copied = {k: v.copy() for k, v in parameters.items()}
    copied["encoder_w"].fill(0.)
    off_target = targets.copy()
    off_target[:, core.VISIBLE] = .05
    _, _, copy_bar, _ = adjoint.loss_and_grad(copied, observed, labels, off_target, mean)
    direction = np.broadcast_to(core.VISIBLE, observed.shape).astype(np.float64)
    direction /= np.linalg.norm(direction)
    analytic = float(np.sum(copy_bar*direction))
    for h in fixture.STEPS:
        central = (loss(copied, observed+h*direction, labels, off_target, mean)
                   -loss(copied, observed-h*direction, labels, off_target, mean))/(2*h)
        error = abs(analytic-central)/(1+abs(analytic)+abs(central))
        if error > 2e-6 or analytic <= 1e-7:
            raise AssertionError("direct visible-pixel copy reward derivative not exercised")
        checks.append({"name": "visible_copy_only", "step": h,
                       "analytic": analytic, "central": central, "scaled_error": error})
    static_checks, fee_errors = [], []
    for route_name, route in static.ROUTES.items():
        value, g, _, _ = static.loss_and_grad(parameters, *batch, route=route)
        log_moment = objective.leaves[route]["log_moment"]
        maximum = log_moment.max()
        expected = (maximum+np.log(np.exp(log_moment-maximum).mean()))/core.ETA-core.PRICE*(len(route)+1)
        fee_errors.append(abs(value-expected))
        for name, array in parameters.items():
            direction = fixture.zero_direction(parameters)
            direction[name] = rng.normal(size=array.shape)
            static_checks += directional(parameters, fixture.normalize(direction), g, batch, route_name+"/"+name, route=route)
        if np.any(g["actor_w"] != 0) or np.any(g["actor_b"] != 0):
            raise AssertionError("static bypass acquired an actor derivative")
    if max(fee_errors) > 2e-13:
        raise AssertionError("fixed-route controller fee shift differs")
    return {"joint_checks": checks, "static_checks": static_checks,
            "maximum_static_fee_shift_error": max(fee_errors), "diagnostics": diagnostics,
            "independent_replay": independent_atoms(tree, objective, targets)}


def omitted_paths(parameters, observed, labels, targets, mean):
    isolated = {k: v.copy() for k, v in parameters.items()}
    isolated["head_w"].fill(0.)
    isolated["actor_w"].fill(0.)
    isolated["actor_w"][0] = [.8, -.4, -.4]
    isolated["actor_w"][4] = [.6, -.3, -.3]
    isolated["actor_w"][8] = [.9, -.45, -.45]
    isolated["actor_b"][:] = [.05, -.02, .03]
    tree = core.forward(isolated, observed, mean)
    objective = core.evaluate(tree, labels, targets)
    gradient, _, diagnostics = adjoint.gradients(tree, objective)
    cases = []
    for name, group, index, omission in (
            ("score_only", "actor_b", 0, "omit_score"),
            ("actor_to_lower_boundary", "body", 68, "omit_actor_state"),
            ("actor_to_encoded_input", "encoder_b", 0, "omit_actor_state"),
            ("drop_lower_readout", "body", 68, "omit_lower_readout")):
        wrong = adjoint.gradients(tree, objective, ablation=omission)[0]
        direction = fixture.zero_direction(isolated)
        direction[group][index] = 1.
        records = directional(isolated, direction, gradient, (observed, labels, targets, mean), name)
        omitted = fixture.contraction(wrong, direction)
        for record in records:
            error = abs(record["central"]-omitted)
            if abs(record["central"]) <= 1e-7 or error <= max(1e-7, 100*abs(record["analytic"]-record["central"])):
                raise AssertionError("missing all8 chain not exposed: "+repr((record, omitted, error)))
            record.update(omission=omission, omitted_analytic=omitted, omitted_absolute_error=error)
        cases += records
    if diagnostics["actor_input_norm"] <= 0:
        raise AssertionError("actor-only observable state/input path was not exercised")
    decoder = {k: v.copy() for k, v in parameters.items()}
    decoder["actor_w"].fill(0.)
    decoder["head_w"].fill(0.)
    decoder["head_w"][0, 10:] = .4
    target = targets.copy()
    target[:, core.MISSING] = .1
    tree = core.forward(decoder, observed, mean)
    g, _, d = adjoint.gradients(tree, core.evaluate(tree, labels, target))
    direction = fixture.zero_direction(decoder)
    direction["body"][68] = 1.
    records = directional(decoder, direction, g, (observed, labels, target, mean), "decoder_to_lower_boundary")
    if d["actor_input_norm"] != 0 or any(abs(r["central"]) <= 1e-7 for r in records):
        raise AssertionError("decoder-only lower state reward path was not exercised")
    return {"negative_checks": cases, "decoder_only_checks": records,
            "actor_only_diagnostics": diagnostics, "decoder_only_diagnostics": d}


def saturated_encoder_checks(teacher_body):
    """Real smooth derivative at raw ±20/±40; not the derivative of F64 rounding."""
    records = []
    with mp.workdps(90):
        sigmoid = lambda z: 1/(1+mp.exp(-z))
        for raw in (20., -20., 40., -40.):
            p = model.initialize(17, teacher_body)
            p["encoder_w"].fill(0.)
            p["encoder_b"].fill(0.)
            visible = np.flatnonzero(core.VISIBLE)[:8]
            p["encoder_w"][visible, 0] = raw/8
            p["adapter"].fill(0.)
            p["adapter"][0, 0] = .7
            p["head_w"].fill(0.)
            p["head_b"].fill(0.)
            p["head_w"][0, 10] = .25
            observed = np.zeros((1, 64))
            observed[:, visible] = 1.
            target = observed.copy()
            target[:, core.MISSING] = .5
            target[0, np.flatnonzero(core.MISSING)[0]] = .3
            mean, labels = np.zeros(64), np.array([0])
            _, gradient, _, _ = static.loss_and_grad(p, observed, labels, target, mean, route=())
            r, a, w = mp.mpf(raw), mp.mpf(float(p["adapter"][0, 0])), mp.mpf(.25)
            encoded = mp.tanh(r)
            initial = sigmoid(mp.mpf(float(teacher_body[68]))+a*encoded)
            image = sigmoid(w*(2*initial-1))
            exact = ((image-mp.mpf(float(target[0, np.flatnonzero(core.MISSING)[0]])))/64
                     *image*(1-image)*w*2*initial*(1-initial)*a/(mp.cosh(r)**2))
            analytic = float(gradient["encoder_b"][0])
            relative = float(abs(mp.mpf(analytic)-exact)/abs(exact))
            local = float(model.tanh_derivative(np.array(raw)))
            local_relative = float(abs(mp.mpf(local)-1/mp.cosh(r)**2)/(1/mp.cosh(r)**2))
            naive = float(1-np.tanh(raw)**2)
            if not analytic or relative > 2e-12 or local_relative > 2e-14 or naive != 0:
                raise AssertionError("stable saturated encoder extension derivative failed: "+repr((raw, analytic, relative, local_relative, naive)))
            records.append({"raw": raw, "analytic_encoder_bias": analytic,
                            "high_precision_encoder_bias": mp.nstr(exact, 45), "relative_error": relative,
                            "stable_local_derivative": local, "local_relative_error": local_relative,
                            "naive_one_minus_tanh_squared": naive,
                            "floating_forward_difference_is_not_a_saturation_gate": True})
    return {"arithmetic_reference": "mpmath 90 decimal digits on exact stored F64 constants",
            "scope": "smooth mathematical extension; no derivative claim for rounded floating point map",
            "checks": records}

"""One real CPU Torch graph for one original fixed two-date control."""
import torch
from ndu_bridge.identity import canonical, number
from ndu_torch_bridge.session import TorchSession, tensor_wire

PREPARE_UNITS = 16384
GRAD_UNITS = 4096
COMPARE_UNITS = 16384


def values(tensor, shape):
    wire = tensor_wire(tensor, 128)
    if wire["shape"] != shape:
        raise ValueError("fixed full20 tensor shape")
    return wire, [number(int(word, 16)) for word in wire["words"]]


def expm1_intent(owner, row, label, elements):
    owner.meter.checkpoint()
    out = row["terminal_expm1"]
    call = {"label": label, "started": True, "returned": False, "elements": elements}
    out["calls"].append(call)
    out["api_intents"] += 1
    out["elements_intended"] += elements
    return call


def expm1_returned(row, call):
    call["returned"] = True
    row["terminal_expm1"]["api_returns"] += 1
    row["terminal_expm1"]["elements_returned"] += call["elements"]


def event_context(case, label):
    # This binds the declared experiment tree. It does not authenticate a real
    # environment law or make the case identifier alone an upstream receipt.
    return {"schema": "ndu.full20.public-event-context.v1", "case": case["id"],
            "node": label, "candidate_original": case["physical"],
            "original_profile": case["original_profile"],
            "original_policy": case["q"],
            "scope": "same declared fixed public two-date tree; no new disclosure"}


def terminal(session, tensor, case, kind, index):
    return session.terminal(tensor, canonical({
        **event_context(case, "terminal"), "kind": kind, "index": index,
        "formula": ("negative-squared-deadline-target-error" if kind == "D"
                    else "negative-squared-late-target-error-before-this-node-fee"),
        "upstream_authentication": False}))


def node(session, probability, children, driver, case, label):
    context = event_context(case, label)
    return session.node(probability, tuple(children), driver, bound=2.0,
        public_history=canonical(context),
        action_receipt=canonical({"context": context, "fee_position":
            "driver k=-price dot this stage allocation, once"}),
        clock_receipt=canonical({"context": context,
            "delta": case["profile"]["dt"], "physical_clock_optimization": False}),
        law_source=canonical({"context": context,
            "event_order": (["single-declared-late-outcome"] if label != "outer"
                            else case["profile"]["event_order"]),
            "law_role": "known_conditional_law", "real_world_authentication": False}),
        law_role="known_conditional_law")


def prepare(owner, budget, row, case, live):
    row["graph_prepare"] = {"started": True, "complete": False,
                            "precharge": PREPARE_UNITS}
    owner.meter.charge(PREPARE_UNITS)
    p = case["profile"]
    q = torch.tensor(case["q"], dtype=torch.float64, device="cpu", requires_grad=True)
    z = torch.tensor(p["initial"], dtype=torch.float64, device="cpu", requires_grad=True)
    alpha = torch.tensor(p["alpha"], dtype=torch.float64, device="cpu", requires_grad=True)
    session = TorchSession(owner, (("q", q), ("z", z), ("alpha", alpha)),
                           budget.guard_reservation)
    live["session"] = session
    live["parameters"] = (q, z, alpha)
    row["parameters_before"] = [tensor_wire(tensor, 28) for tensor in (q, z, alpha)]
    length, price = q.new_tensor(p["length"]), q.new_tensor(p["price"])
    target_d, target_l = q.new_tensor(p["deadline_targets"]), q.new_tensor(p["late_targets"])
    first_state = z+q[0]
    last_state = first_state.unsqueeze(0)+q[1:]
    # Exactly three expm1 API calls: 4 denominator, 4 early, 16 late elements.
    # No clamp or hand-written curve backward; alpha reaches both numerator and
    # denominator, and z/q0 reach all four late branches in this same graph.
    row["terminal_expm1"] = {"api_intents": 0, "api_returns": 0,
        "elements_intended": 0, "elements_returned": 0, "calls": [],
        "cdf": "domain analytic truncated exponential; not Gaussian or clamped"}
    argument = -alpha*length
    call = expm1_intent(owner, row, "denominator", 4)
    raw = torch.expm1(argument)
    expm1_returned(row, call)
    denominator = -raw
    argument = -alpha*first_state
    call = expm1_intent(owner, row, "first_quality", 4)
    raw = torch.expm1(argument)
    expm1_returned(row, call)
    first_quality = -raw/denominator
    argument = -alpha.unsqueeze(0)*last_state
    call = expm1_intent(owner, row, "last_quality", 16)
    raw = torch.expm1(argument)
    expm1_returned(row, call)
    last_quality = -raw/denominator.unsqueeze(0)
    deadline = -((first_quality.unsqueeze(0)-target_d)**2).sum(dim=1)
    late_gross = -((last_quality-target_l)**2).sum(dim=1)
    early_cost = (price*q[0]).sum()
    late_cost = (price.unsqueeze(0)*q[1:]).sum(dim=1)
    snapshots, flat = {}, {}
    for name, tensor, shape in (
        ("first_state", first_state, [4]), ("last_state", last_state, [4, 4]),
        ("denominator", denominator, [4]), ("first_quality", first_quality, [4]),
        ("last_quality", last_quality, [4, 4]), ("deadline", deadline, [4]),
        ("late_gross", late_gross, [4]), ("early_cost", early_cost, []),
        ("late_cost", late_cost, [4])):
        snapshots[name], flat[name] = values(tensor, shape)
    row["terminal_graph_words"] = snapshots
    for i in range(4):
        if (not 0 <= flat["first_state"][i] <= p["length"][i]
                or any(not 0 <= flat["last_state"][4*j+i] <= p["length"][i]
                       for j in range(4)) or flat["denominator"][i] <= 0):
            raise ValueError("actual Torch state/positive-denominator boundary")
    if (any(not 0 <= x <= 1 for x in flat["first_quality"]+flat["last_quality"])
            or any(not -2 <= x <= 0 for x in flat["deadline"]+flat["late_gross"])
            or any(x < 0 for x in flat["early_cost"]+flat["late_cost"])):
        raise ValueError("actual terminal/quality/fee domain; no clipping")
    owner.meter.checkpoint()
    terminals_d = tuple(terminal(session, deadline[j], case, "D", j) for j in range(4))
    terminals_g = tuple(terminal(session, late_gross[j], case, "G", j) for j in range(4))
    constants = tuple(q.new_tensor(p[name]) for name in
                      ("dt", "discount", "utility_curvature", "risk_weight"))
    late = []
    row["forward_nodes"] = []
    for j in range(4):
        driver = torch.stack((-late_cost[j], *constants))
        child = node(session, q.new_tensor([1.0]), (terminals_g[j],), driver,
                     case, "late"+str(j))
        late.append(child)
        row["forward_nodes"].append({"role": "late"+str(j), "parent_root_record_index": j,
            "forward_id": child.forward_id, "tensor": tensor_wire(child.value, 1)})
    driver = torch.stack((-early_cost, *constants))
    outer = node(session, q.new_tensor(p["probability"]), terminals_d+tuple(late),
                 driver, case, "outer")
    row["forward_nodes"].append({"role": "outer", "parent_root_record_index": 4,
        "forward_id": outer.forward_id, "tensor": tensor_wire(outer.value, 1)})
    live.update(outer=outer, late=tuple(late), deadline=deadline)
    row["graph_prepare"]["complete"] = True
    owner.meter.checkpoint()


def request_grad(owner, row, live):
    owner.meter.charge(GRAD_UNITS)
    value = live["outer"].value
    seed = value.new_tensor(1.0)
    item = {"started": True, "returned": False, "first_error": None,
            "seed_f64_hex": "3ff0000000000000", "inputs": ["q[5,4]", "z[4]", "alpha[4]"],
            "create_graph": False, "retain_graph": False, "precharge": GRAD_UNITS}
    row["autograd_requests"] = [item]
    try:
        gradients = torch.autograd.grad(value, live["parameters"],
            grad_outputs=seed, retain_graph=False,
            create_graph=False, allow_unused=False)
        item["returned"] = True
        live["gradients"] = gradients
        owner.meter.checkpoint()
    except BaseException as error:
        item["first_error"] = {"type": type(error).__name__, "message": str(error)}
        raise


def observe_and_compare(owner, row, live, case, compare):
    owner.meter.charge(COMPARE_UNITS)
    row["comparison_precharge"] = COMPARE_UNITS
    tensors = (("value", live["outer"].value, []),
               ("deadline", live["deadline"], [4]),
               ("q_gradient", live["gradients"][0], [5, 4]),
               ("z_gradient", live["gradients"][1], [4]),
               ("alpha_gradient", live["gradients"][2], [4]))
    observed, wires = {}, {}
    for label, tensor, shape in tensors:
        wires[label], flat = values(tensor, shape)
        observed[label] = (flat[0] if shape == [] else
                           [flat[4*i:4*i+4] for i in range(5)] if shape == [5, 4] else flat)
    observed["late"], wires["late"] = [], []
    for child in live["late"]:
        wire, flat = values(child.value, [])
        wires["late"].append(wire)
        observed["late"].append(flat[0])
    row["observed_tensor_words"] = wires
    row["observed"] = observed
    row["parameters_after"] = [tensor_wire(tensor, 28) for tensor in live["parameters"]]
    if row["parameters_after"] != row["parameters_before"]:
        raise RuntimeError("shared q/z/alpha tensor identity/version/content changed")
    compare(row, observed, case, owner.meter.checkpoint)
    owner.meter.checkpoint()

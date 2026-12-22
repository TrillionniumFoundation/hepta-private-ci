"""New finite joint-catalogue decoder; not a revision of frozen R3.

Pure library source: no dispatch, installation, optimizer, sampler, or native claim.
The caller must preregister public target-free full-byte candidate catalogues.
It enumerates the entire declared finite integer-output law, retaining its
probability graph. Q32 utilities are actual constants of those fixed bytes;
there is no straight-through or value-anchor substitution.
"""
import hashlib
from fractions import Fraction
from pathlib import Path

SCHEMA = "hepta.new-finite-joint-catalogue-total-gradient.v1"
PINS = {
    "original": "4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8",
    "codec": "628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36",
    "joint": "99fc1ebffbebde727a616d3a2a9f48b2209af6cbe0714bf73662d988295f6a4b",
    "interface": "2d3eb109dae886f058b3675111004952069de4aa7855ea55a4c450863531aa96",
}
MAX_SUPPORT_BYTES = 1048576
MAX_DECISION_NODES = 9
MAX_JOINT_EDGES = 81
TEMPERATURE = Fraction(1, 4)
FIXED_FEES = (Fraction(10, 64), Fraction(25, 64), Fraction(39, 64))
ALLOCATION_MENU = (
    (32768, 16384, 8192, 8192),
    (8192, 32768, 16384, 8192),
    (8192, 8192, 32768, 16384),
    (16384, 8192, 8192, 32768),
)


def need(ok, why):
    if not ok:
        raise ValueError(why)


def bind_modules(original, codec, joint, interface):
    modules = dict(original=original, codec=codec, joint=joint, interface=interface)
    for name, module in modules.items():
        path = Path(module.__file__)
        need(path.is_absolute() and path.is_file() and not path.is_symlink(),
             "source-bound caller must provide a regular actual module")
        with path.open("rb") as stream:
            raw = stream.read(65537)
        need(len(raw) <= 65536 and hashlib.sha256(raw).hexdigest() == PINS[name],
             "complete exact actual dependency: " + name)
    need(original.codec is codec and joint.codec is codec and joint.original is original
         and interface.codec is codec and interface.original is original
         and interface.joint is joint and original.torch is joint.torch is interface.torch,
         "one actual connected generator/autograd implementation")
    return original.torch


def prepare_public_support(codec, support):
    """No target, encoder, parameter, reward or future sampled mark is an input."""
    need(type(support) is tuple and len(support) == 4,
         "four fixed allocation support lists")
    total = 0
    prepared = []
    for action, candidates in enumerate(support):
        need(type(candidates) is tuple and len(candidates) == 2,
             "two preregistered joint byte outcomes per allocation")
        need(candidates[0] != candidates[1], "distinct observable outcomes within allocation")
        rows = []
        for raws in candidates:
            need(type(raws) is tuple and len(raws) == 4
                 and all(type(raw) is bytes for raw in raws),
                 "all four complete immutable output payloads")
            total += sum(map(len, raws))
            need(total <= MAX_SUPPORT_BYTES, "complete finite support byte budget")
            decoded = tuple(codec.decode(mode, raw) for mode, raw in enumerate(raws))
            need(all(codec.output_complete(mode, value) for mode, value in enumerate(decoded)),
                 "every declared outcome has valid complete original codecs")
            rows.append({"raws": raws, "decoded": decoded,
                         "sha256": tuple(hashlib.sha256(raw).hexdigest() for raw in raws)})
        prepared.append(tuple(rows))
    return tuple(prepared), total


def full_finite_objective(original, codec, joint, interface, model, actor, targets,
                          support, fees, remaining, check, arm="implicit_cubic_q8over9"):
    """Return the complete differentiable finite-law objective and its actual tape.

    This law differs from R3. It uses smooth five-action coverage probabilities,
    four fixed *interior* simultaneous allocations, and a joint categorical
    decoder over two full-byte outcomes per allocation. No Hamilton/fine64
    projection, argmax allocation or deterministic rounded-head emission is used.
    The operator and per-decision STOP convention are the original cubic ones.

    Public support and fees must be frozen before targets are provided. Caller
    registration must prove that provenance; this function cannot infer it.
    """
    torch = bind_modules(original, codec, joint, interface)
    need(torch.is_grad_enabled() and not torch.is_inference_mode_enabled(),
         "this entry constructs a real gradient graph; inference-only mode is rejected")
    need(type(model) is original.NeuralMedia and not model.static,
         "actual shared original nonstatic generator")
    need(type(actor) is dict and set(actor) == {"inputs", "embedding", "mask"},
         "only public original actor inputs")
    need(type(actor["inputs"]) is tuple and len(actor["inputs"]) == 4
         and all(type(raw) is bytes for raw in actor["inputs"]), "four original public inputs")
    embedding, mask = actor["embedding"], actor["mask"]
    need(tuple(embedding.shape) == (4, 768) and embedding.dtype == torch.float32
         and embedding.device.type == "cpu" and tuple(mask.shape) == (4,)
         and bool(torch.all(mask == 1)), "same actual completed-four initializer interface")
    need(type(remaining) is int and remaining in (1, 2), "finite one/two decision budget")
    need(arm in joint.ARMS, "same declared mean/cubic preference arms")
    need(type(fees) is tuple and fees == FIXED_FEES
         and all(type(fee) is Fraction for fee in fees),
         "unchanged exact base depth fees; no adaptive repricing")
    need(type(targets) is tuple and len(targets) == 4 and all(value[0] for value in targets),
         "training targets only in actual terminal quality")
    prepared, support_bytes = prepare_public_support(codec, support)
    raw0 = actor["inputs"]
    decoded0 = tuple(codec.decode(mode, raw) for mode, raw in enumerate(raw0))
    need(all(codec.output_complete(mode, value) for mode, value in enumerate(decoded0)),
         "complete original public input codecs")
    counters, records = {}, []
    prior_stage = joint.COUNTER_STAGE
    decision_count = edge_count = 0
    seen_public = set()

    def utility(decoded, depth):
        # These bytes do not depend on theta under this new fixed-support law.
        quality = tuple(codec.quality(mode, decoded[mode], targets[mode]) for mode in range(4))
        q32 = codec.q32(codec.joint_quality(quality) - fees[depth])
        need(0 <= q32 <= (1 << 32),
             "whole proposed law must be rejected if any actual payoff leaves the cube; do not prune by targets")
        return torch.tensor(q32 / (1 << 32), dtype=torch.float64), (str(q32), str(1 << 32))

    def observation(decoded):
        values = joint.feedback(decoded, counters)
        return torch.tensor(values, dtype=torch.float32)

    def score_candidates(heads, rows, allocation):
        scores = []
        for row in rows:
            term = []
            # Actual text-head logits score the exact 64-token EOS-padded sequence.
            tokens = list(row["decoded"][0][1])
            need(len(tokens) <= 63, "complete frozen text support")
            tokens += [256] * (64 - len(tokens))
            indices = torch.tensor(tokens, dtype=torch.int64).reshape(64, 1)
            text = torch.log_softmax(heads[0].to(torch.float64), dim=-1).gather(1, indices).mean()
            term.append(text)
            for mode in (1, 2, 3):
                values = row["decoded"][mode][1]
                if mode == 2:
                    represented = [value / 32768 for value in values]
                else:
                    represented = [2 * value / 255 - 1 for value in values]
                reference = torch.tensor(represented, dtype=torch.float64)
                term.append(-((heads[mode].to(torch.float64) - reference) ** 2).mean()
                            / (2 * float(TEMPERATURE) ** 2))
            # One joint outcome contains all four payloads. This is not four
            # independently sampled modality selectors or renamed portfolio shares.
            score = sum((allocation[m] / 65536) * term[m] for m in range(4))
            need(bool(torch.isfinite(score.detach())), "finite joint decoder score")
            scores.append(score)
        logits = torch.stack(scores)
        return torch.softmax(logits, dim=0)

    def visit(h, raws, decoded, public_history, budget, depth):
        nonlocal decision_count, edge_count
        check()
        need(public_history not in seen_public,
             "one decision per complete visible history; do not merge private branches by latent guesses")
        seen_public.add(public_history)
        decision_count += 1
        need(decision_count <= MAX_DECISION_NODES, "finite declared full enumeration")
        joint.bump(counters, "policy")
        p = model.policy(h, budget, mask).to(torch.float64)
        need(tuple(p.shape) == (5,) and bool(torch.isfinite(p.detach()).all())
             and bool(torch.all(p.detach() > 0)), "five finite actual neural policy probabilities")
        p = p / p.sum()
        action_probability = (1 + 11 * p) / 16
        stop, stop_exact = utility(decoded, depth)
        child_values, edge_weights = [stop], [action_probability[4]]
        edge_records = [{"kind": "STOP", "exact_Q32": stop_exact}]
        obs = observation(decoded)
        for action, allocation in enumerate(ALLOCATION_MENU):
            check()
            pre = interface.control(model, h, allocation, obs, budget, mask, counters)
            heads = []
            for mode in range(4):
                check()
                joint.bump(counters, "head")
                value = model.head(pre, mode, 0)
                shape = (64, 257) if mode == 0 else (codec.LENGTHS[mode],)
                need(tuple(value.shape) == shape and bool(torch.isfinite(value.detach()).all()),
                     "complete actual shared head tensor")
                heads.append(value)
            conditional = score_candidates(heads, prepared[action], allocation)
            for outcome, row in enumerate(prepared[action]):
                check()
                weight = action_probability[action] * conditional[outcome]
                need(bool(torch.isfinite(weight.detach())) and bool(weight.detach() > 0),
                     "positive native represented joint support; underflow is a failed qualification")
                next_history = public_history + (allocation, row["raws"])
                if budget == 1:
                    value, exact = utility(row["decoded"], depth + 1)
                    edge = {"kind": "TERMINAL", "exact_Q32": exact}
                else:
                    next_obs = observation(row["decoded"])
                    after = interface.control(model, pre, allocation, next_obs, budget, mask, counters, post=True)
                    value = visit(after, row["raws"], row["decoded"], next_history, budget - 1, depth + 1)
                    edge = {"kind": "CONTINUATION"}
                child_values.append(value)
                edge_weights.append(weight)
                edge_records.append(dict(edge, action=action, outcome=outcome,
                                         allocation=allocation, output_sha256=row["sha256"]))
            del heads
        edge_count += len(edge_weights)
        need(edge_count <= MAX_JOINT_EDGES, "full joint-edge enumeration bound")
        # Actual proxy_ce retains weight derivatives. Here terminal values are
        # authentic fixed-support integer payoffs, not Q32-anchored soft values.
        result = joint.proxy_ce(child_values, [weight.detach() for weight in edge_weights], arm)
        need(bool(torch.isfinite(result.detach())) and bool((result.detach() >= 0) & (result.detach() <= 1)),
             "finite declared recursive preference")
        records.append({"public_history": public_history, "depth": depth,
                        "weights": tuple(edge_weights), "successor_values": tuple(child_values),
                        "value": result, "edges": tuple(edge_records)})
        return result

    try:
        joint.COUNTER_STAGE = "proxy"  # existing counters only; no old record is rewritten
        joint.bump(counters, "initial")
        h0 = model.initial(embedding, mask)
        # Public information is the visible input/history, not theta-dependent h0 bytes.
        root_history = (raw0, tuple(int(value) for value in mask.tolist()))
        value = visit(h0, raw0, decoded0, root_history, remaining, 0)
    finally:
        joint.COUNTER_STAGE = prior_stage
    need(value.requires_grad, "actual connected parameter/embedding graph is required")
    expected_nodes = 1 if remaining == 1 else 9
    need(decision_count == expected_nodes and edge_count == 9 * expected_nodes,
         "all fixed-support paths actually constructed")
    return value, {
        "schema": SCHEMA, "new_protocol_not_frozen_R3": True,
        "complete_finite_joint_catalogue_law": True,
        "decision_nodes": decision_count, "joint_edges": edge_count,
        "support_bytes": support_bytes, "support_whole_bytes": support,
        "allocation_menu": ALLOCATION_MENU, "fees": fees, "operator_arm": arm,
        "calls": counters, "graph_records": tuple(records),
        "encoder_embedding_has_graph": embedding.requires_grad,
        "new_encoder_VJP_calls_inside_this_function": 0,
        "external_root_weight_to_apply_once": Fraction(1, 8),
        "old_R3_or_general_foundation_success_claimed": False,
        "integer_codec_STE_used": False,
        "native_uniform_arithmetic_error_bound_proved": False,
    }

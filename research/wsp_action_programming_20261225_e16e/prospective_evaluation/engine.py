from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
import numpy as np
from common import require, wire

LABELS = ("e6", "zero159", "teacher_occupancy_direct__budget_bias", "teacher_occupancy_adam__budget_bias")


def build_world(public, interfaces, actor):
    mapping = interfaces.planning["enumerate_states"](interfaces.ctx, public, True, 5461)
    states = sorted(mapping.values(), key=lambda state: state["tick"])
    indices = {wire(state).decode().rstrip("\n"): position for position, state in enumerate(states)}
    require(indices[wire(interfaces.ctx.initial(public)).decode().rstrip("\n")] == 0, "ROOT_STATE")
    masks = [interfaces.ctx.legal(public, state) for state in states]
    own = interfaces.planning["OwnTableLaw"](actor, interfaces.ctx)
    laws = {}
    for law_name, law in (("learned", own), ("independent", interfaces.ctx.law)):
        oracle = interfaces.ctx.Oracle(public, law, actor.artifact["confusion"])
        raw = interfaces.law_graph(interfaces.ctx, public, states, indices, oracle)
        laws[law_name] = {name: value.tolist() if isinstance(value, np.ndarray) else value for name, value in raw.items()}
    return dict(public=public, states=states, masks=masks, root=0, raw_laws=laws)


def actor_features(world, actor):
    hidden, parent, actions = [], [], []
    prediction_word_mismatches = 0
    public_features = actor.predict.__func__.__globals__["public_features"]
    for state, mask in zip(world["states"], world["masks"], strict=True):
        prediction = actor.predict(world["public"], state)
        public = public_features(world["public"], state)
        representation = np.r_[public, np.asarray(prediction["mass"]), np.asarray(prediction["bank"])]
        layer = np.tanh(actor.network["w1"] @ representation + actor.network["b1"])
        out = actor.network["w2"] @ layer + actor.network["b2"]
        authoritative = np.asarray([*prediction["q"][1:4], prediction["logit"]], dtype="<f8")
        prediction_word_mismatches += int(np.count_nonzero(authoritative.view("u8") != out.astype("<f8").view("u8")))
        hidden.append(np.r_[layer, 1.0])
        parent.append(out)
        actions.append(int(np.argmax(np.where(mask, prediction["q"], -np.inf))))
    require(prediction_word_mismatches == 0, "ACTOR_WORD_DIFFERENCE")
    return np.asarray(hidden, dtype="<f8"), np.asarray(parent, dtype="<f8"), np.asarray(actions, dtype="u1")


def decode(world, hidden, parent, actor_actions, learned, risk, feature_rows, policy, parameters, eta, counts):
    local_counts = Counter()
    augmented = risk.augment(learned, world["states"], local_counts)
    counts.update(local_counts)
    physical, features = feature_rows(np, hidden, world, augmented["keys"], eta)
    posterior = [Fraction(value) for value in world["raw_laws"]["learned"]["posterior"]]
    actions = {"e6": actor_actions[physical].tobytes()}
    for label, delta in {"zero159": np.zeros((3, 53)), **parameters}.items():
        selected = bytearray(len(physical))
        for row, position in enumerate(physical):
            selected[row], scores = policy.action(np, parent[position, :3], 0.0, features[row], posterior[position], world["masks"][position], "direct159", delta)
            counts["original_single_state_decoder_calls"] += 1
        actions[label] = bytes(selected)
    require(tuple(actions) == LABELS, "FOUR_POLICIES_ONLY")
    return augmented, actions


def exact_pmf(law, posterior, augmented, actions, bounded, counts):
    keys, indices = augmented["keys"], augmented["index"]
    require(len(actions) == len(keys), "ACTION_EXTENT")
    occupancy = [Fraction()] * len(keys)
    occupancy[0] = Fraction(1)
    payoff = defaultdict(Fraction)
    calls = fees = completion = Fraction()
    for number, ((position, fee), action) in enumerate(zip(keys, actions, strict=True)):
        require(law["masks"][position][action], "ILLEGAL_ACTION")
        mass = occupancy[number]
        if not mass:
            continue
        calls = bounded(calls + mass)
        if action == 0:
            payoff[-fee] = bounded(payoff[-fee] + mass)
        elif action in (4, 5):
            correct = posterior[position] if action == 5 else 1 - posterior[position]
            payoff[1 - fee] = bounded(payoff[1 - fee] + mass * correct)
            payoff[-1 - fee] = bounded(payoff[-1 - fee] + mass * (1 - correct))
            completion += mass
        else:
            for probability, child, cost in law["edges"][position][action]:
                destination = indices[(child, fee + cost)]
                require(destination > number, "SELECTED_DAG_EDGE")
                occupancy[destination] = bounded(occupancy[destination] + mass * probability)
                fees = bounded(fees + mass * probability * cost)
                counts["exact_selected_edges"] += 1
        counts["exact_positive_states"] += 1
    payoff = {reward: mass for reward, mass in payoff.items() if mass}
    require(sum(payoff.values(), Fraction()) == 1 and 1 <= calls <= 7 and all(-3 <= reward <= 1 for reward in payoff), "EXACT_PMF_SUPPORT_MASS")
    mean = bounded(sum((reward * mass for reward, mass in payoff.items()), Fraction()))
    counts["exact_unique_PMF_computations"] += 1
    return dict(payoff=payoff, mean=mean, calls=calls, fees=fees, completion=completion)


def evaluate_law(law, posterior, augmented, actions, bounded, counts):
    unique_actions, distributions, aliases = {}, [], {}
    for label in LABELS:
        action = actions[label]
        if action not in unique_actions:
            unique_actions[action] = len(distributions)
            distributions.append(exact_pmf(law, posterior, augmented, action, bounded, counts))
        else:
            counts["whole_action_PMF_aliases"] += 1
        aliases[label] = unique_actions[action]
        counts["requested_label_law_PMFs"] += 1
    return distributions, aliases


def encoded_distribution(value):
    return dict(payoff=[[str(reward), str(mass)] for reward, mass in sorted(value["payoff"].items())], **{name: str(value[name]) for name in ("mean", "calls", "fees", "completion")})


def compare_distribution(actual, expected):
    require(actual["payoff"] == {Fraction(reward): Fraction(mass) for reward, mass in expected["payoff"]}, "EXACT_PAYOFF_MASS_DIFFERENCE")
    for name in ("mean", "calls", "fees", "completion"):
        require(actual[name] == Fraction(expected[name]), "EXACT_" + name.upper() + "_DIFFERENCE")
    require(sum((Fraction(mass) for reward, mass in expected["payoff"]), Fraction()) == 1, "REFERENCE_MASS")


def frozen_actions(actions, augmented):
    vectors, aliases, unique = [], {}, {}
    for label in LABELS:
        if actions[label] not in unique:
            unique[actions[label]] = len(vectors)
            vectors.append(actions[label].hex())
        aliases[label] = unique[actions[label]]
    key_body = wire([[position, str(fee)] for position, fee in augmented["keys"]])
    return dict(type="actions", vectors=vectors, aliases=aliases, rows=len(augmented["keys"]), key_sha256=hashlib.sha256(key_body).hexdigest())

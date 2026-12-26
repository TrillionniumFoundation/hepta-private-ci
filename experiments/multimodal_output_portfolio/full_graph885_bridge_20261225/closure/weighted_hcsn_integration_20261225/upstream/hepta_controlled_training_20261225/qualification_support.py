"""Independent finite-tree and directional checks; no benchmark inputs."""
import hashlib
import numpy as np
import controlled_qvi as model
from controlled_objective import evaluate
from physics import q

TEACHER_SHA = "5b796d072b9b80a4e317132f229344f880b45e9982a4f96290caa2df3f2098de"
STEPS = (2e-5, 1e-5)


def fixture(path):
    raw = path.read_bytes()
    # The exact main teacher identity is also recorded in every receipt.
    if (len(raw) != 1526 or raw[:8] != b"HCSNQ001"
            or hashlib.sha256(raw).hexdigest() != TEACHER_SHA):
        raise ValueError("invalid pinned teacher fixture")
    body = np.frombuffer(raw, dtype="<f8", count=76, offset=198).copy()
    rng = np.random.default_rng(202612258)
    targets = rng.uniform(.15, .85, (3, 64))
    observed = np.where(model.VISIBLE, targets, 0.)
    mean = np.where(model.VISIBLE, .5, 0.)
    parameters = model.initialize(17, body)
    parameters["adapter"] = rng.normal(0, .12, (8, 6))
    return parameters, observed, np.array([1, 4, 8]), targets, mean


def zero_direction(parameters):
    return {name: np.zeros_like(value) for name, value in parameters.items()}


def normalize(direction):
    norm = np.sqrt(sum(np.sum(v*v) for v in direction.values()))
    return {name: value/norm for name, value in direction.items()}


def perturb(parameters, direction, scale):
    return {name: value+scale*direction[name] for name, value in parameters.items()}


def contraction(gradient, direction):
    return float(sum(np.sum(gradient[name]*value) for name, value in direction.items()))


def loss(parameters, observed, labels, targets, mean):
    return evaluate(model.forward(parameters, observed, mean), labels, targets).loss


def directional(parameters, direction, gradient, observed, labels, targets, mean, name):
    analytic = contraction(gradient, direction)
    result = []
    for h in STEPS:
        central = (loss(perturb(parameters, direction, h), observed, labels, targets, mean)
                   - loss(perturb(parameters, direction, -h), observed, labels, targets, mean))/(2*h)
        scaled = abs(analytic-central)/(1+abs(analytic)+abs(central))
        result.append({"name": name, "step": h, "analytic": analytic,
                       "central": central, "scaled_error": scaled})
    return result


def replay_and_atoms(tree, objective, targets):
    """Replay each path separately; explicitly sum all 70 joint atoms."""
    n = len(tree.observed)
    moment = np.zeros(n)
    total_probability = np.zeros(n)
    state_error = output_error = 0.
    for path, node in tree.nodes.items():
        initial = q.initial_state(tree.parameters["body"], tree.encoded, tree.parameters["adapter"])
        sequence = [tree.encoded+tree.offsets[a-1] for a in path for _ in range(model.TICKS)]
        inputs = np.stack(sequence) if sequence else tree.encoded
        replay = q.rollout(tree.parameters["body"], inputs, len(sequence), state=initial)
        state_error = max(state_error, *(float(np.max(np.abs(a-b))) for a, b in
                                        zip(replay.state(len(sequence)).arrays(), node.state.arrays())))
        features = replay.features(len(sequence))
        outputs = features @ tree.parameters["head_w"]+tree.parameters["head_b"]
        output_error = max(output_error, float(np.max(np.abs(outputs-node.outputs))))
        weights = np.exp(outputs[:, :10]-outputs[:, :10].max(axis=1, keepdims=True))
        probabilities = weights/weights.sum(axis=1, keepdims=True)
        image = tree.observed.copy()
        image[:, model.MISSING] = q.sigmoid(outputs[:, 10:])
        quality = 1-np.mean((image-targets)**2, axis=1)
        rewards = .5*quality[:, None]-model.PRICE*model.work(len(path))+np.zeros_like(probabilities)
        rewards[np.arange(n), objective.labels] += .5
        reach = np.ones(n)
        prefix = ()
        for action in path:
            reach *= tree.nodes[prefix].policy[:, action]
            prefix += (action,)
        reach *= node.policy[:, 0]
        joint = reach[:, None]*probabilities
        total_probability += joint.sum(axis=1)
        moment += np.sum(joint*np.exp(-model.ETA*rewards), axis=1)
    direct_loss = float(np.log(moment.mean())/model.ETA)
    error = abs(direct_loss-objective.loss)
    if state_error > 2e-12 or output_error > 2e-12 or error > 2e-13:
        raise AssertionError("shared prefix or complete joint-atom equality failed")
    if np.max(np.abs(total_probability-1)) > 2e-14:
        raise AssertionError("independent joint probability does not sum to one")
    return {"state_max_abs": state_error, "output_max_abs": output_error,
            "joint_atom_loss_error": error, "independent_atoms": n*70}

"""Actual QVI encoder/body/dual-head composition and exact token-law NDU."""
import numpy as np

import qvi_batch as q


DEPTHS = (0, 16, 32, 64)
PRICE = .0005
VISIBLE = ((np.indices((8, 8)).sum(axis=0) % 2) == 0).ravel()
MISSING = ~VISIBLE


def initialize(arm, seed, teacher_body):
    if arm not in ("fixed", "conditioned", "direct"):
        raise ValueError("unknown arm")
    rng = np.random.default_rng(seed)
    parameters = {"encoder_w": rng.normal(0, 1/8, (64, 5)), "encoder_b": np.zeros(5),
                  "head_w": rng.normal(0, .25, (8, 42)), "head_b": np.zeros(42)}
    if arm == "direct":
        parameters.update(hidden_w=rng.normal(0, 1/np.sqrt(5), (5, 8)), hidden_b=np.zeros(8))
    else:
        parameters["body"] = np.array(teacher_body, dtype=np.float64, copy=True)
        if arm == "conditioned":
            parameters["adapter"] = np.zeros((8, 6))
    return parameters


def forward(parameters, centered_images, arm):
    encoded = np.tanh(centered_images @ parameters["encoder_w"] + parameters["encoder_b"])
    if arm == "direct":
        hidden = np.tanh(encoded @ parameters["hidden_w"]+parameters["hidden_b"])
        features = hidden[:, None, :]
        trace = None
    else:
        trace = q.rollout(parameters["body"], encoded, max(DEPTHS), adapter=parameters.get("adapter"))
        features = np.stack([trace.features(depth) for depth in DEPTHS], axis=1)
    outputs = features @ parameters["head_w"] + parameters["head_b"]
    return {"encoded": encoded, "features": features, "outputs": outputs, "trace": trace}


def probabilities(outputs):
    logits = outputs[..., :10]
    shifted = logits-np.max(logits, axis=-1, keepdims=True)
    exp = np.exp(shifted)
    return exp/exp.sum(axis=-1, keepdims=True), q.sigmoid(outputs[..., 10:])


def joint_loss(outputs, labels, targets, work, eta):
    """Negative global CE over contexts, exits and the actual random token.

    Token reward is .5 times the realized correctness indicator. Image reward
    is .5 times one minus mean squared error. All are combined before exp.
    The image here is continuous; serialization is independently evaluated.
    """
    if eta < 0 or not np.isfinite(eta):
        raise ValueError("eta must be nonnegative")
    p, image = probabilities(outputs)
    n, exits = p.shape[:2]
    labels = np.asarray(labels, dtype=np.int64)
    if labels.shape != (n,) or targets.shape != (n, 32) or np.shape(work) != (exits,):
        raise ValueError("inconsistent objective shape")
    if np.any(labels < 0) or np.any(labels >= 10):
        raise ValueError("invalid token target")
    py = np.take_along_axis(p, labels[:, None, None], axis=2)[..., 0]
    difference = image-targets[:, None, :]
    # Visible pixels are copied exactly; only 32 missing pixels carry error.
    image_quality = 1-np.sum(difference**2, axis=2)/64
    base = .5*image_quality-PRICE*np.asarray(work)[None, :]
    centered_label = -p.copy()
    for i, label in enumerate(labels):
        centered_label[i, :, label] += 1
    if eta == 0:
        weight = np.full((n, exits), 1/(n*exits))
        loss = -np.mean(base+.5*py)
        token_bar = (-.5*weight*py)[..., None]*centered_label
    else:
        d = -np.expm1(-eta*.5)
        conditional = 1-d*py
        log_moment = -eta*base+np.log(conditional)
        maximum = np.max(log_moment)
        exp = np.exp(log_moment-maximum)
        weight = exp/exp.sum()
        loss = (maximum+np.log(np.mean(exp)))/eta
        token_bar = (-weight*d*py/(eta*conditional))[..., None]*centered_label
    image_bar = weight[..., None]*difference/64*q.sigmoid_derivative(outputs[..., 10:])
    output_bar = np.concatenate((token_bar, image_bar), axis=2)
    if not np.isfinite(loss) or not np.isfinite(output_bar).all():
        raise FloatingPointError("nonfinite joint NDU objective")
    return float(loss), output_bar, {"mean_correct_probability": float(py.mean()),
                                     "mean_image_mse": float(1-image_quality.mean())}


def gradients(parameters, centered_images, arm, cache, output_bar):
    features, encoded = cache["features"], cache["encoded"]
    result = {name: np.zeros_like(value) for name, value in parameters.items()}
    result["head_w"] = features.reshape(-1, 8).T @ output_bar.reshape(-1, 42)
    result["head_b"] = output_bar.sum(axis=(0, 1))
    feature_bar = output_bar @ parameters["head_w"].T
    if arm == "direct":
        hidden_bar = feature_bar[:, 0]*(1-features[:, 0]**2)
        result["hidden_w"] = encoded.T @ hidden_bar
        result["hidden_b"] = hidden_bar.sum(0)
        encoded_bar = hidden_bar @ parameters["hidden_w"].T
    else:
        trace = cache["trace"]
        by_depth = {depth: feature_bar[:, j] for j, depth in enumerate(DEPTHS)}
        body_bar, input_bar, initial_bar = q.pullback(trace, q.feature_cotangents(trace, by_depth))
        initial_body, initial_input, adapter_bar = q.initial_pullback(
            parameters["body"], encoded, parameters.get("adapter"), trace.initial, initial_bar)
        result["body"] = body_bar+initial_body
        encoded_bar = input_bar.sum(0)+initial_input
        if adapter_bar is not None:
            result["adapter"] = adapter_bar
    encoder_bar = encoded_bar*(1-encoded**2)
    result["encoder_w"] = centered_images.T @ encoder_bar
    result["encoder_b"] = encoder_bar.sum(0)
    if any(not np.isfinite(value).all() for value in result.values()):
        raise FloatingPointError("nonfinite full model gradient")
    return result


def static_work(arm):
    # Prespecified research tariff: encoder 1, paired heads 2, each QVI tick 1.
    # Direct has one extra hidden layer. These are not measured CPU/MAC units.
    return np.array([4.] if arm == "direct" else [3.+d for d in DEPTHS])


def train_step(parameters, centered_images, labels, targets, arm, eta):
    cache = forward(parameters, centered_images, arm)
    loss, output_bar, metrics = joint_loss(cache["outputs"], labels, targets, static_work(arm), eta)
    return loss, gradients(parameters, centered_images, arm, cache, output_bar), metrics


def observable_features(cache):
    """415 visible numbers; labels, reconstruction targets and rewards absent."""
    if cache["trace"] is None:
        raise ValueError("direct baseline has no QVI state")
    n = len(cache["encoded"])
    columns = []
    for j, depth in enumerate(DEPTHS):
        # At entry to this decision, encoder, ticks and j earlier calls spent.
        spent = 1+depth+j
        depth_budget = np.broadcast_to(np.array([depth/64, (71-spent)/71]), (n, 2))
        law = cache["trace"].state(depth).flat()
        law[:, :8] = 2*(law[:, :8]-q.LOW)/q.SPAN-1
        columns.append(np.concatenate((law, cache["features"][:, j],
                                       cache["encoded"], depth_budget), axis=1))
    return np.stack(columns, axis=1)


def exact_output_law(outputs, labels, targets, observed_images, work, eta=4., *, quantize=True):
    """Complete ten-token law; grayscale image is deterministic at each exit."""
    p, missing_pixels = probabilities(outputs)
    image = np.broadcast_to(observed_images[:, None], outputs.shape[:2]+(64,)).copy()
    image[:, :, MISSING] = missing_pixels
    if quantize:
        image = np.rint(image*255).astype(np.uint8).astype(np.float64)/255
    quality = 1-np.mean((image-targets[:, None])**2, axis=2)
    reward = .5*quality[..., None]-PRICE*np.asarray(work)[None, :, None]+np.zeros_like(p)
    for i, label in enumerate(labels):
        reward[i, :, label] += .5
    moment = np.sum(p*np.exp(-eta*reward), axis=2)
    ce = -np.log(moment)/eta
    return {"probabilities": p, "image": image, "reward_atoms": reward,
            "exp_moment": moment, "conditional_ce": ce, "image_quality": quality}

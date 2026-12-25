"""Fixed-profile NumPy arithmetic for the new checked whole-path contract.

No candidate is imported or run while this source-only draft is prepared.
The action predicate concerns exact-real linear logits, not rounded softmax.
"""
import numpy as np

LIMIT = (1 << 62) - 1


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Profile:
    def __init__(self, data, sha256, seed):
        require(data["schema"] == "hepta.quantized-actor.profile.v1"
                and data["actor_id"] == f"pre_{seed}_confidence"
                and data["arm"] == "confidence"
                and data["certification_target"] == "exact-real-linear-argmax-only",
                "Only the three fixed old pre-confidence profiles are in scope")
        self.data, self.sha256, self.seed = data, sha256, seed
        self.scale = data["input_exponent"]
        require(type(self.scale) is int and self.scale in (20, 24), "Fixed prepared scale")
        weight, bias = data["integer_weight"], data["integer_bias"]
        limits, bounds = data["input_abs_limits"], data["accumulator_abs_bounds"]
        thresholds = data["strict_gap_thresholds"]
        require(len(weight) == 96 and all(len(row) == 3 for row in weight)
                and len(bias) == len(bounds) == 3 and len(limits) == 96
                and len(thresholds) == 3 and all(len(row) == 3 for row in thresholds),
                "Complete fixed-profile dimensions")
        integers = [v for row in weight for v in row] + bias + limits + bounds
        require(all(type(v) is int and -(1 << 63) <= v < (1 << 63) for v in integers),
                "Check Python integers before conversion to int64")
        require(limits == [(1024 if i == 92 else 1) << self.scale for i in range(96)]
                and all(type(v) is int and v > 0 for row in thresholds for v in row),
                "Fixed confidence domain and strict integer thresholds")
        exact_bounds = [abs(bias[j]) + sum(limits[i] * abs(weight[i][j])
                        for i in range(96)) for j in range(3)]
        require(bounds == exact_bounds and all(0 <= v <= LIMIT for v in bounds),
                "Exact absolute sum bounds before any vectorized arithmetic")
        self.integer_weight = np.asarray(weight, dtype=np.int64)
        self.integer_bias = np.asarray(bias, dtype=np.int64)
        self.input_limits = np.asarray(limits, dtype=np.int64)
        self.bounds, self.thresholds = tuple(bounds), tuple(tuple(row) for row in thresholds)
        self.weight = np.asarray([[float.fromhex(v) for v in row]
                                  for row in data["raw_weight_hex"]], dtype=np.float64)
        self.bias = np.asarray([float.fromhex(v) for v in data["raw_bias_hex"]], dtype=np.float64)
        require(self.weight.shape == (96, 3) and self.bias.shape == (3,)
                and np.isfinite(self.weight).all() and np.isfinite(self.bias).all(),
                "Finite retained F64 parameters")
        for value in (self.integer_weight, self.integer_bias, self.input_limits, self.weight, self.bias):
            value.setflags(write=False)


def feature_storage(x):
    require(isinstance(x, np.ndarray) and x.shape == (96,) and x.dtype == np.dtype("<f8")
            and x.flags.c_contiguous and x.strides == (8,) and x.nbytes == 768,
            "Live contiguous little-endian binary64[96] is required")


def confidence_status(x):
    """The same global finite -> continuous -> used -> onehot -> r priority."""
    feature_storage(x)
    if not np.isfinite(x).all():
        return 12
    if (np.any((x[:16] < -1) | (x[:16] > 1))
            or np.any((x[16:92] < 0) | (x[16:92] > 1))
            or np.any((x[93:] < 0) | (x[93:] > 1))):
        return 13
    if not np.isin(x[90:92], (0.0, 1.0)).all() or x[90] + x[91] > 1:
        return 14
    if not np.isin(x[16:26], (0.0, 1.0)).all() or float(x[16:26].sum()) != 1.0:
        return 15
    return 16 if abs(float(x[92])) > 1024 else 0


def numpy_scores(x, profile):
    status = confidence_status(x)
    if status:
        return status, None
    scaled = np.ldexp(x, profile.scale)
    rounded = np.rint(scaled)
    require(np.isfinite(rounded).all() and np.all(np.abs(rounded) <= profile.input_limits),
            "RNE must remain inside the proved integer box before casting")
    integers = rounded.astype(np.int64)
    scores = integers @ profile.integer_weight + profile.integer_bias
    result = tuple(int(v) for v in scores)
    require(all(abs(v) <= bound for v, bound in zip(result, profile.bounds)),
            "NumPy int64 dot escaped its exact absolute sum bounds")
    return 0, result


def strict_action(scores, legal, profile):
    require(len(scores) == 3 and all(type(v) is int for v in scores)
            and len(legal) == 3 and all(type(v) is bool for v in legal) and legal[0],
            "Three signed scores and Boolean menu including STOP")
    require(all(abs(v) <= bound for v, bound in zip(scores, profile.bounds)),
            "Actor output is outside its frozen bound")
    allowed = [i for i in range(3) if legal[i]]
    action = max(allowed, key=lambda i: (scores[i], -i))
    passed = all(scores[action] - scores[i] >= profile.thresholds[action][i]
                 for i in allowed if i != action)
    return action, passed


def f64_action(x, profile, legal, direct=False):
    logits = x.reshape(1, 96) @ profile.weight + profile.bias
    require(np.isfinite(logits).all(), "Finite F64 actor logits")
    masked = np.where(legal, logits, -np.inf)
    if direct:
        return int(np.argmax(masked[0])), logits[0], None
    exp = np.exp(masked - np.max(masked, axis=-1, keepdims=True))
    probability = exp / exp.sum(axis=-1, keepdims=True)
    require(np.isfinite(probability).all(), "Finite legacy shifted-exp/sum probability")
    return int(np.argmax(probability[0])), logits[0], probability[0]

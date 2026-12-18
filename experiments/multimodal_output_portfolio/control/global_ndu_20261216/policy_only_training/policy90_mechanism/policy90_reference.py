"""CPU/F64 policy90 research module; no rollout, sampler, fees, or RNG."""
import torch

POLICY_PARAMETER_COUNT = 90
BASE_FEATURE_COUNT = 16
FEATURE_COUNT = 17
POLICY_LOGIT_BOUND = 1.5
MAX_COUNT = 2 ** 52


def _tensor(value, shape, name):
    if (not isinstance(value, torch.Tensor) or value.device.type != "cpu"
            or value.dtype != torch.float64 or value.layout != torch.strided):
        raise TypeError(name + " must be a strided CPU float64 tensor")
    if value.shape != shape:
        raise ValueError(name + " has the wrong shape")
    if not bool(torch.isfinite(value).all()):
        raise ArithmeticError(name + " must be finite")
    return value


def extend85(phi85):
    """Embed old 16x5+bias in 17x5+bias; preserve the old bias location."""
    _tensor(phi85, (85,), "phi85")
    return torch.cat((phi85[:80], phi85.new_zeros(5), phi85[80:]))


def lambda40_policy():
    """Six fixed nonzero coefficients; an analytic witness, not a checkpoint."""
    values = [0.0] * POLICY_PARAMETER_COUNT
    values[0], values[4] = -20.0, 20.0
    values[80], values[84] = 40.0, -40.0
    values[86], values[87] = -40.0, -40.0
    return torch.tensor(values, dtype=torch.float64, device="cpu")


def policy90(phi90, encoded, barriers, gaps, counts, remaining, step, profile):
    """State is the original actor state AFTER the policy fee has been paid.

    The returned feature has one extra entry: encoded[0]*tanh(latest_T_count).
    The logical 17x5 matrix is evaluated as the original 16x5 expression plus
    the interaction row. The added term is unconditional, including at zero
    weights, so its derivative with respect to the five new weights remains.
    """
    _tensor(phi90, (POLICY_PARAMETER_COUNT,), "phi90")
    _tensor(encoded, (2,), "encoded")
    if (type(barriers) not in (tuple, list) or type(gaps) not in (tuple, list)
            or len(barriers) != 4 or len(gaps) != 4):
        raise ValueError("four scalar barriers and gaps are required")
    barriers, gaps = tuple(barriers), tuple(gaps)
    for name, sequence in (("barrier", barriers), ("gap", gaps)):
        for value in sequence:
            _tensor(value, (), name)
            if not bool(value > 0):
                raise ValueError(name + " must be positive")
    if type(counts) in (tuple, list) and len(counts) == 4:
        counts = tuple(counts)
    if (type(counts) is not tuple or len(counts) != 4
            or any(type(n) is not int or not 0 <= n <= MAX_COUNT for n in counts)):
        raise ValueError("four fixed nonnegative exact counts are required")
    if (type(remaining) is not int or type(step) is not int
            or type(profile.budget) is not int or type(profile.horizon) is not int
            or not 0 <= remaining <= profile.budget or not 0 <= step <= profile.horizon
            or type(profile.cost_refine) is not tuple or len(profile.cost_refine) != 4
            or any(type(c) is not int or c <= 0 for c in profile.cost_refine)):
        raise ValueError("fixed budget, step, and refinement costs required")
    g = torch.stack(gaps)
    voltage = torch.stack(barriers) - g
    base = torch.cat((encoded, torch.tanh(g), torch.tanh(voltage),
                      torch.tanh(phi90.new_tensor(counts)),
                      phi90.new_tensor([remaining / max(1, profile.budget),
                                        step / max(1, profile.horizon)])))
    _tensor(base, (BASE_FEATURE_COUNT,), "base features")
    chi = encoded[0] * base[10]
    features = torch.cat((base, chi.reshape(1)))
    base_raw = base @ phi90[:80].reshape(BASE_FEATURE_COUNT, 5) + phi90[85:]
    raw = base_raw + chi * phi90[80:85]
    _tensor(raw, (5,), "policy input")
    logits = POLICY_LOGIT_BOUND * torch.tanh(raw)
    legal = tuple(i for i, c in enumerate(profile.cost_refine) if c <= remaining) + (4,)
    log_probabilities = torch.log_softmax(logits[list(legal)], dim=0)
    probabilities = torch.exp(log_probabilities)
    _tensor(probabilities, (len(legal),), "policy probabilities")
    if bool((probabilities <= 0).any()):
        raise ArithmeticError("legal policy probability outside F64 range")
    return features, logits, legal, log_probabilities, probabilities

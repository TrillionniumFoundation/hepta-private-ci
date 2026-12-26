import numpy as np


SHAPES = ((48, 85), (48,), (3, 48), (3,), (3, 4))
NAMES = ('w1', 'b1', 'continuation_w2', 'continuation_b2', 'risk_coefficients')
SIZES = tuple(int(np.prod(shape)) for shape in SHAPES)
OFFSETS = np.cumsum((0, *SIZES))


def unpack(parameters):
    assert parameters.shape == (4287,) and np.isfinite(parameters).all()
    return tuple(parameters[start:stop].reshape(shape) for start, stop, shape
                 in zip(OFFSETS[:-1], OFFSETS[1:], SHAPES, strict=True))


def initial_parameters(model):
    network = model['network']
    values = (network['w1'], network['b1'], network['w2'][:3], network['b2'][:3], np.zeros((3, 4)))
    arrays = [np.asarray(value, dtype='<f8') for value in values]
    assert tuple(array.shape for array in arrays) == SHAPES
    return np.concatenate([array.ravel() for array in arrays])


def continuation(parameters, encoder_inputs, risk_features):
    encoder_weights, encoder_bias, head_weights, head_bias, risk_weights = unpack(parameters)
    hidden = np.tanh(encoder_inputs @ encoder_weights.T + encoder_bias)
    predictions = hidden @ head_weights.T + head_bias + risk_features @ risk_weights.T
    return predictions, hidden


def decode(parameters, encoder_input, risk_feature, fixed_posterior, legal_mask):
    predictions, _hidden = continuation(parameters, np.asarray(encoder_input).reshape(1, 85),
                                         np.asarray(risk_feature).reshape(1, 4))
    belief = float(2 * fixed_posterior - 1)
    shift = float(risk_feature[2])
    scores = np.array([0.0, *predictions[0], -belief - shift, belief - shift])
    mask = np.asarray(legal_mask, dtype=bool)
    assert mask.shape == (6,) and mask.any() and np.isfinite(scores).all()
    return int(np.argmax(np.where(mask, scores, -np.inf))), scores


def objective(parameters, fixture, backward=False):
    predictions, hidden = continuation(parameters, fixture['encoder_inputs'], fixture['risk_features'])
    residual_predictions = predictions - fixture['parent_q']
    improvements = np.sum(fixture['coefficients'] * residual_predictions[fixture['pair_rows']], axis=1)
    hinges = np.maximum(fixture['rhs'] - improvements, 0.0)
    weighted = fixture['weights'] * hinges
    loss = float(hinges @ weighted)
    if not backward:
        return loss
    score_gradient = np.zeros_like(predictions)
    np.add.at(score_gradient, fixture['pair_rows'], (-2 * weighted)[:, None] * fixture['coefficients'])
    head_weights = unpack(parameters)[2]
    hidden_gradient = (score_gradient @ head_weights) * (1 - hidden * hidden)
    gradients = (hidden_gradient.T @ fixture['encoder_inputs'], hidden_gradient.sum(axis=0),
                 score_gradient.T @ hidden, score_gradient.sum(axis=0),
                 score_gradient.T @ fixture['risk_features'])
    gradient = np.concatenate([array.ravel() for array in gradients])
    assert np.isfinite(loss) and np.isfinite(gradient).all()
    return loss, gradient


def finite_difference_check():
    parameters = 0.035 * np.sin(np.arange(4287, dtype=np.float64) * 0.37)
    fixture = dict(encoder_inputs=0.2 * np.sin(np.arange(340).reshape(4, 85) * 0.23),
                   risk_features=0.3 * np.cos(np.arange(16).reshape(4, 4) * 0.31),
                   parent_q=np.zeros((4, 3)), pair_rows=np.array([0, 1, 2, 3, 0, 2]),
                   coefficients=np.array([[1, 0, 0], [0, -1, 0], [1, -1, 0], [-1, 0, 1], [0, 1, 0], [0, 0, -1]]),
                   rhs=np.array([0.4, -0.25, 0.3, -0.2, 0.2, 0.3]), weights=np.arange(1, 7) / 21)
    loss, gradient = objective(parameters, fixture, True)
    epsilon = 2.0 ** -18
    records = []
    for name, start, stop in zip(NAMES, OFFSETS[:-1], OFFSETS[1:], strict=True):
        assert np.linalg.norm(gradient[start:stop]) > 1e-10
        for coordinate in (int(start), int((start + stop) // 2), int(stop - 1)):
            upper, lower = parameters.copy(), parameters.copy()
            upper[coordinate] += epsilon
            lower[coordinate] -= epsilon
            numerical = (objective(upper, fixture) - objective(lower, fixture)) / (2 * epsilon)
            absolute_error = abs(numerical - gradient[coordinate])
            assert absolute_error <= 5e-8 + 2e-6 * abs(numerical)
            records.append(dict(block=name, coordinate=coordinate, absolute_error=float(absolute_error)))
    direction = np.cos(np.arange(4287) * 0.19)
    direction /= np.linalg.norm(direction)
    numerical = (objective(parameters + epsilon * direction, fixture)
                 - objective(parameters - epsilon * direction, fixture)) / (2 * epsilon)
    directional_error = abs(numerical - float(gradient @ direction))
    assert directional_error <= 5e-8 + 2e-6 * abs(numerical)
    return dict(passed=True, coordinates=records, directional_absolute_error=directional_error,
                objective=loss, epsilon=epsilon, synthetic_backward_calls=1, finite_difference_forwards=32)

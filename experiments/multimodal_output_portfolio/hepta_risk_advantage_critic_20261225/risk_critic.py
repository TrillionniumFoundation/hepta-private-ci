"""Fixed ridge projection of paired conditional risk or mean-loss advantages."""
from dataclasses import dataclass
import numpy as np

ETA, PRICE, RIDGE = 4., .0005, .01
CRITIC_WORK, CAP = 4, 39
PATHS = ((), (1,), (2,), (1, 1), (1, 2), (2, 1), (2, 2))
NAMES = ('static_Emit', 'static_A', 'static_B', 'static_AA', 'static_AB', 'static_BA', 'static_BB')
STATIC_WORK = np.array([3+16*len(p) for p in PATHS], dtype=np.int64)
KINDS = ('risk', 'mean_loss')


def features(value):
    a = np.asarray(value)
    if a.dtype != np.float64 or a.ndim != 2 or a.shape[1] != 15 or not len(a) or not np.isfinite(a).all():
        raise ValueError('Features must be nonempty finite F64 rows of length 15')
    return a


def bounds(kind):
    cost = PRICE*STATIC_WORK
    if kind == 'risk':
        return (np.exp(-ETA*(1-cost[1:]))-np.exp(ETA*cost[0]),
                np.exp(ETA*cost[1:])-np.exp(-ETA*(1-cost[0])))
    if kind == 'mean_loss':
        return cost[1:]-cost[0]-1, cost[1:]-cost[0]+1
    raise ValueError('Undeclared critic target')


def paired_targets(probability, quality):
    p, g = np.asarray(probability), np.asarray(quality)
    if (p.dtype != np.float64 or g.dtype != np.float64 or p.ndim != 3
            or p.shape[1:] != (7, 10) or not len(p) or g.shape != p.shape
            or not np.isfinite(p).all() or not np.isfinite(g).all()
            or np.any(p < 0) or np.any(p > 1) or np.any(g < 0) or np.any(g > 1)
            or not np.allclose(p.sum(axis=2), 1., rtol=0, atol=2e-14)):
        raise ValueError('Invalid complete seven-path ten-token law')
    net = g-PRICE*STATIC_WORK[None, :, None]
    moments = np.sum(p*np.exp(-ETA*net), axis=2)
    mean_loss = -np.sum(p*net, axis=2)
    targets = {'risk': moments[:, 1:]-moments[:, :1],
               'mean_loss': mean_loss[:, 1:]-mean_loss[:, :1]}
    for kind, a in targets.items():
        lower, upper = bounds(kind)
        if np.any(a < lower-2e-14) or np.any(a > upper+2e-14):
            raise FloatingPointError('Paired target exceeded its reward range')
    return targets, moments, mean_loss


@dataclass
class Critic:
    kind: str
    mean: np.ndarray
    scale: np.ndarray
    coefficient: np.ndarray
    intercept: np.ndarray
    fit_rows: int


def validate(critic):
    if not isinstance(critic, Critic) or critic.kind not in KINDS:
        raise ValueError('Unknown critic model')
    for name, shape in (('mean', (15,)), ('scale', (15,)),
                        ('coefficient', (15, 6)), ('intercept', (6,))):
        a = getattr(critic, name)
        if not isinstance(a, np.ndarray) or a.dtype != np.float64 or a.shape != shape or not np.isfinite(a).all():
            raise ValueError('Invalid critic array: '+name)
    if (not isinstance(critic.fit_rows, int) or isinstance(critic.fit_rows, bool)
            or critic.fit_rows <= 0 or np.any(critic.scale <= 0)):
        raise ValueError('Invalid critic sample count or normalization')


def fit(value, target, kind):
    z, y = features(value), np.asarray(target)
    lower, upper = bounds(kind)
    if (y.dtype != np.float64 or y.shape != (len(z), 6) or not np.isfinite(y).all()
            or np.any(y < lower-2e-14) or np.any(y > upper+2e-14)):
        raise ValueError('Invalid fit targets')
    constant = z.max(axis=0) == z.min(axis=0)
    mean = z.mean(axis=0)
    mean[constant] = z[0, constant]
    centered = z-mean
    centered[:, constant] = 0.
    scale = np.sqrt(np.mean(centered**2, axis=0))
    scale[constant] = 1.
    if not np.isfinite(scale).all() or np.any(scale <= 0):
        raise FloatingPointError('Unrepresentable fit normalization')
    x, intercept = centered/scale, y.mean(axis=0)
    gram = x.T @ x+len(z)*RIDGE*np.eye(15)
    rhs = x.T @ (y-intercept)
    coefficient = np.linalg.solve(gram, rhs)
    result = Critic(kind, mean, scale, coefficient, intercept, len(z))
    validate(result)
    residual = x @ coefficient+intercept-y
    kkt = (gram @ coefficient-rhs)/len(z)
    stats = {'kind': kind, 'fit_rows': len(z), 'coefficient_words': 96,
             'normalization_words': 30, 'constant_coordinates': np.flatnonzero(constant).tolist(),
             'ridge': RIDGE, 'linear_solves': 1, 'linear_system_dimension': 15,
             'right_hand_sides': 6, 'maximum_normal_equation_residual': float(np.max(np.abs(kkt))),
             'mean_squared_error': float(np.mean(np.sum(residual**2, axis=1))),
             'objective': float(np.mean(np.sum(residual**2, axis=1))+RIDGE*np.sum(coefficient**2)),
             'maximum_intercept_gradient': float(2*np.max(np.abs(residual.mean(axis=0)))),
             'population_calibration_proven': False}
    return result, stats


def predict(critic, value):
    validate(critic)
    z = features(value)
    raw = ((z-critic.mean)/critic.scale) @ critic.coefficient+critic.intercept
    if not np.isfinite(raw).all():
        raise FloatingPointError('Nonfinite critic prediction')
    lower, upper = bounds(critic.kind)
    return np.column_stack((np.zeros(len(z)), np.clip(raw, lower, upper)))


def choose(critic, value):
    advantage = predict(critic, value)
    return np.argmin(advantage, axis=1), advantage


def ce(moment):
    a = np.asarray(moment)
    if a.dtype != np.float64 or a.ndim != 1 or not len(a) or not np.isfinite(a).all() or np.any(a <= 0):
        raise ValueError('Invalid conditional moments')
    maximum = float(a.max())
    result = float(-(np.log(maximum)+np.log((a/maximum).mean()))/ETA)
    if not np.isfinite(result):
        raise FloatingPointError('Unrepresentable certainty equivalent')
    return result

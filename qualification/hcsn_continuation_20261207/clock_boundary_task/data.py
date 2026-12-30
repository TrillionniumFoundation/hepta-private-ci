"""Fresh independent delayed-query populations; no existing result files read."""
import numpy as np


def population(seed, count):
    rng = np.random.default_rng(seed)
    a = rng.uniform(-1, 1, count).astype(np.float32)
    b = rng.uniform(-1, 1, count).astype(np.float32)
    query = rng.choice(np.array([-1., 1.], dtype=np.float32), count)
    second = rng.integers(14, 21, count)
    target = np.where(query > 0, a, b).astype(np.float32)
    x = np.zeros((count, 40, 5), dtype=np.float32)
    for index in range(count):
        x[index, :4, 0], x[index, :4, 1] = a[index], 1.
        start = second[index]
        x[index, start:start+4, 2], x[index, start:start+4, 3] = b[index], 1.
        x[index, 30:, 4] = query[index]
    reconstructed_a = (x[:, :, 0]*x[:, :, 1]).sum(1)/4
    reconstructed_b = (x[:, :, 2]*x[:, :, 3]).sum(1)/4
    if not np.array_equal(target, np.where(query > 0, reconstructed_a, reconstructed_b)):
        raise AssertionError('independent delayed-query labels do not reconstruct')
    return {'inputs': x, 'target': target, 'a':a, 'b':b, 'query':query, 'second_start':second}


def views(pop, seed):
    x, y = pop['inputs'], pop['target']
    amplitude = x.copy()
    amplitude[:, :, (0, 2)] *= 1.5
    timing = np.zeros_like(x)
    rng = np.random.default_rng(seed+1000000)
    first = rng.integers(0, 5, len(x))
    second = rng.integers(12, 25, len(x))
    query = rng.integers(29, 36, len(x))
    for i in range(len(x)):
        timing[i, first[i]:first[i]+4, 0], timing[i, first[i]:first[i]+4, 1] = pop['a'][i], 1.
        timing[i, second[i]:second[i]+4, 2], timing[i, second[i]:second[i]+4, 3] = pop['b'][i], 1.
        timing[i, query[i]:, 4] = pop['query'][i]
    noise = x.copy()
    noise[:, :, (0, 2)] += np.random.default_rng(seed+2000000).normal(0, .03, (len(x), 40, 2)).astype(np.float32)
    return {'id': (x, y, .025), 'amplitude': (amplitude, 1.5*y, .025),
            'timing': (timing, y, .025), 'noise': (noise, y, .025),
            'half_step': (np.repeat(x, 2, axis=1), y, .0125),
            'quarter_step': (np.repeat(x, 4, axis=1), y, .00625)}

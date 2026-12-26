"""Descriptive hot-process CPU comparison of the two MAP policies."""

import argparse
import json
import os
import platform
import time
from pathlib import Path

import numpy as np
import scipy

from model import infer_map, select, train
from run import checked, data


def measure(folder):
    read = checked(folder)
    model = train(*data(read('data_train.npz')))
    dev, _, ids = data(read('data_select.npz'))
    policies = {k: v[0] for k, v in select(dev, ids, model).items()}
    result = dict(numpy=np.__version__, scipy=scipy.__version__,
                  python=platform.python_version(), arch=platform.machine(),
                  thread_limit=os.environ.get('OPENBLAS_NUM_THREADS'))
    for split in ('test', 'ood'):
        inputs, _, _ = data(read(f'data_{split}.npz'))
        # Warm up both paths. This pass also provides reference arrays.
        refs = {k: infer_map(inputs, model, rule) for k, rule in policies.items()}
        durations = {k: [] for k in policies}
        for i in range(8):
            for k in list(policies)[::(1 if i % 2 == 0 else -1)]:
                start = time.perf_counter_ns()
                outputs, paid = infer_map(inputs, model, policies[k])
                elapsed = time.perf_counter_ns() - start
                durations[k].append(elapsed / 1e6)
                np.testing.assert_array_equal(refs[k][1], paid)
                for actual, ref in zip(outputs, refs[k][0], strict=True):
                    np.testing.assert_array_equal(actual, ref)
        result[split] = {'batch': len(inputs[0]), 'milliseconds': durations,
                         'median_ms': {k: np.median(v) for k, v in durations.items()}}
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    print(json.dumps(measure(parser.parse_args().folder), indent=2))

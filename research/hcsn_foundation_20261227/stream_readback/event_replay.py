"""Opt-in functional comparison of a private, verified stream and a CPU stem."""
from hashlib import sha256
from pathlib import Path
import time

import numpy as np

from event_rows import require
from tools.hcsn.direct_stem_20261227.qualification_helpers import digest, execute, source_pins
from tools.hcsn.direct_stem_20261227.qualification_reference import protected_head_candidate


def compare(left, right, *, exact=False):
    keys = {'state', 'hidden'} | {'head.' + k for k in
                                 ('PERC', 'MEM', 'PRED', 'CTRL', 'VERIFY', 'ACT', 'LEARN')}
    require(left.keys() == right.keys() == keys, 'output groups')
    maximum = 0.
    for key in sorted(keys):
        a, b = left[key], right[key]
        require(a.shape == b.shape and a.size and a.dtype == b.dtype == np.float32
                and np.isfinite(a).all() and np.isfinite(b).all(), 'output contract')
        if exact:
            require(a.tobytes() == b.tobytes(), 'byte identity')
        else:
            require(np.allclose(a, b, atol=2e-4, rtol=2e-5), 'parity tolerance')
        maximum = max(maximum, float(abs(a-b).max()))
    return maximum


def archival_checks(base, path, expected_sha256, inputs):
    """Compare with pre-existing device runs. This performs no new GPU work."""
    require(digest(path) == expected_sha256, 'archived reference')
    with np.load(path, allow_pickle=False) as data:
        require(data['inputs'].dtype == inputs.dtype and np.array_equal(data['inputs'], inputs),
                'frozen archive inputs')
        return {prefix: compare(base, {k: data[prefix+'.'+k] for k in base})
                for prefix in ('cpu', 'sequential')}


def replay(mirror, manifest_sha256, inputs, independent, private_patch):
    from tools.hcsn.direct_stem_20261227.consumer import load_direct_stem
    from tools.hcsn.direct_stem_20261227.head_patch import install_cpu, save_candidate

    require(inputs.shape == (4, 6, 32), 'frozen event fixture axes')
    start = time.perf_counter()
    model, receipt = load_direct_stem(Path(mirror))
    require(receipt['manifest_sha256'] == manifest_sha256, 'mirror generation')
    load_s = time.perf_counter() - start
    base, _, timing = execute(model, inputs)
    require(timing['finite'] and not timing['gradients_present']
            and not timing['hidden_requires_grad'], 'inference')
    parity = compare(independent, base)
    first, state, _ = execute(model, inputs[:, :3])
    second, _, _ = execute(model, inputs[:, 3:], state=state)
    resumed = {k: np.concatenate((v, second[k]), axis=1) if k != 'state'
               else second[k] for k, v in first.items()}
    split = compare(resumed, base)
    name = 'ACT'
    head = model.heads[name]
    candidate = protected_head_candidate(
        head.weight.detach().numpy(), head.bias.detach().numpy(),
        np.stack((base['hidden'][0, 0], base['hidden'][1, 2])), base['hidden'][3, 5])
    require(candidate['accepted'], 'candidate fit')
    private_patch = Path(private_patch)
    private_patch.mkdir(mode=0o700)
    pins = source_pins()
    save_candidate(private_patch, name, candidate, manifest_sha256, pins)
    require(install_cpu(model, private_patch, manifest_sha256, pins)['bytes_exact'], 'assignment')
    try:
        after, _, _ = execute(model, inputs)
        key = 'head.' + name
        delta = after[key] - base[key]
        error = max(abs(float(delta[0, 0, 0])), abs(float(delta[1, 2, 0])))
        shift = float(delta[3, 5, 0])
        require(error <= 2e-5 and abs(shift-.03125) <= 2e-4, 'finite anchors')
        require(np.isfinite(delta).all() and after[key][..., 1:].tobytes() ==
                base[key][..., 1:].tobytes(), 'unchanged coordinates')
        compare({**after, key: base[key]}, base, exact=True)
    finally:
        require(install_cpu(model, private_patch, manifest_sha256, pins,
                            rollback=True)['bytes_exact'], 'restoration')
    rolled, _, _ = execute(model, inputs)
    compare(rolled, base, exact=True)
    return base, dict(groups=len(base), compared_f32=sum(v.size for v in base.values()),
                      inputs_sha256=sha256(inputs.tobytes()).hexdigest(),
                      independent_max_abs=parity, split_max_abs=split,
                      head=name, anchor_max_abs=error, target_shift=shift,
                      other_groups_exact=True, rollback_exact=True,
                      load_cpu_s=load_s, forward_cpu_s=timing['wall_seconds'],
                      production_admission=False, utility_measured=False)

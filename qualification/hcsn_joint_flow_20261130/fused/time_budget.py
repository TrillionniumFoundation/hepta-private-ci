"""Common active-time and common-update comparisons for the two COCO encoders."""
import json
import os
import time

import numpy as np
import torch
from torch.nn import functional as F

from train import BASE, HERE, Pair, WallPair, embed, install, load, sha

BUDGETS = [2.0, 8.0, 24.0]


def snapshot(model):
    return {name: value.detach().clone() for name, value in model.state_dict().items()}


def metrics(model, data, first, last):
    result = embed(model, *data, first, last)
    return {key: [float(v) for v in values] for key, values in result.items() if key != "per_image"}


def main():
    torch.set_num_threads(1)
    if hasattr(os, 'sched_setaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    fresh = HERE.parent / 'compact/semantic/fresh'
    sources = [fresh / name for name in ['train_dev.npz', 'novel_features.npz', 'novel_labels.npz']]
    expected = ['ac9d7ec456849d1820e398a14c1485e9c4b96b26c36a8272d6924b98f6cf7d20',
                '06408b25688da43a6d98c1836d79b36ca3dc7f9ba9f8ac94719f1da8ebb3d8a3',
                '99c980b5caf2c6af20f4158ed85112cf1efdb1a09c554b8598eeba54c0949c1c']
    assert [sha(path) for path in sources] == expected
    with np.load(sources[0]) as f:
        train = torch.from_numpy(f['images']), torch.from_numpy(f['captions'].astype('int64')), f['owners']
    with np.load(sources[1]) as f, np.load(sources[2]) as l:
        held = torch.from_numpy(f['images']), torch.from_numpy(f['captions'].astype('int64')), l['owners']
    pools = [np.flatnonzero(train[2] == i) for i in range(2048)]
    quotes = json.loads((BASE / 'quotes.json').read_text())
    begin = time.perf_counter()
    load()
    doc = dict(compiler_check_seconds=time.perf_counter()-begin, torch=str(torch.__version__),
               protocol_sha=sha(HERE / 'TIME_PROTOCOL.md'), data_sha=expected, runs=[])
    for seed in [17, 41, 73]:
        start = time.perf_counter()
        rng = np.random.default_rng(seed)
        schedule = []
        for _ in range(10000):
            ids = rng.choice(2048, 32, replace=False)
            schedule.append((ids, np.array([rng.choice(pools[i]) for i in ids])))
        sampler_s = time.perf_counter() - start
        for arm in (['native','attention'] if seed != 41 else ['attention','native']):
            start = time.perf_counter()
            torch.manual_seed(seed)
            model = install(WallPair('full',2048,quotes)) if arm == 'native' else Pair('transformer',2048,quotes)
            optimizer = torch.optim.AdamW(model.parameters(), lr=.002, weight_decay=.001)
            creation = time.perf_counter() - start
            checkpoints = {}
            previous = None
            active = 0.
            copy_s = 0.
            for step, (ids, cap) in enumerate(schedule, 1):
                # Exact previous state covers even an unexpectedly slow step.
                before = time.perf_counter()
                previous = snapshot(model) if any(str(b) not in checkpoints for b in BUDGETS) else None
                copy_s += time.perf_counter()-before
                t = time.perf_counter()
                model.train()
                scores = model.img(train[0][ids]) @ model.txt(train[1][cap]).T / .10
                labels = torch.arange(len(ids))
                loss = (F.cross_entropy(scores,labels)+F.cross_entropy(scores.T,labels))/2
                optimizer.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(),float('inf'),error_if_nonfinite=True)
                optimizer.step()
                duration = time.perf_counter() - t
                for budget in BUDGETS:
                    if active <= budget < active+duration:
                        checkpoints[str(budget)] = (step-1, active, previous)
                active += duration
                if step == 256:
                    checkpoints['step256'] = (step, active, snapshot(model))
                if len(checkpoints) == 4:
                    break
            assert len(checkpoints) == 4
            row = dict(seed=seed, arm=arm, setup_s=creation, sampler_10000_steps_s=sampler_s, snapshot_s=copy_s,
                       params=sum(p.numel() for p in model.parameters()), checkpoints={})
            for key,(steps,seconds,state) in checkpoints.items():
                model.load_state_dict(state)
                t = time.perf_counter()
                dev = metrics(model,train,2048,2304)
                score = metrics(model,held,0,1024)
                row['checkpoints'][key] = dict(steps=steps,active_s=seconds,dev=dev,held=score,eval_s=time.perf_counter()-t)
            doc['runs'].append(row)
            print(seed, arm, {k:(v['steps'],v['held']['mean'][1]) for k,v in row['checkpoints'].items()},flush=True)
            (HERE / 'time_results.json').write_text(json.dumps(doc,indent=2)+'\n')

if __name__ == '__main__':
    main()

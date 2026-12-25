"""Prepare the matched Fashion-MNIST panel. All indices refer to official training order."""
import io
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import torch
from torchvision.datasets import FashionMNIST
from torchvision.datasets.utils import check_integrity
from confirmatory import prepare as mnist

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PRIVATE = HERE / 'private'
OUT = HERE / 'checkpoints'
CONFIG = mnist.CONFIG
TARGETS = (9, 2)
SEEDS = CONFIG['seeds']
read = lambda path: json.loads(path.read_text())


def prepare():
    torch.set_num_threads(4)
    PRIVATE.mkdir(mode=0o700, exist_ok=True)
    raw = ROOT / 'data/FashionMNIST/raw'
    hashes = {}
    for name, md5 in FashionMNIST.resources:
        path = raw / name
        if not check_integrity(path, md5):
            raise ValueError(f'Missing or invalid official archive {path}')
        with gzip.open(path, 'rb') as stream:
            payload = stream.read()
        dest = path.with_suffix('')
        if not dest.exists():
            dest.write_bytes(payload)
        hashes[dest.name] = hashlib.sha256(payload).hexdigest()
        assert mnist.sha(dest) == hashes[dest.name]
    ds = FashionMNIST(ROOT / 'data', train=True)
    assert ds.targets.bincount().tolist() == [6000] * 10
    g = torch.Generator().manual_seed(CONFIG['split_seed'])
    train, val, repair = [], [], []
    subsets = {t: [] for t in TARGETS}
    for label in range(10):
        ids = torch.where(ds.targets == label)[0]
        ids = ids[torch.randperm(len(ids), generator=g)].tolist()
        nval = round((len(ids) - 20) * CONFIG['validation_fraction'])
        repair.extend(ids[:20])
        val.extend(ids[20:20+nval])
        available = ids[20+nval:]
        train.extend(available)
        for target in TARGETS:
            retained = round(len(available) * .01) if label == target else len(available)
            subsets[target].extend(available[:retained])
    assert len(set(train + val + repair)) == len(train + val + repair) == 60000
    assert [len(train), len(val), len(repair)] == [53820, 5980, 200]
    assert all(len(ids) == 48492 and set(ids) <= set(train) for ids in subsets.values())
    rx, ry = mnist.data_for(repair, ds)
    buf = io.BytesIO()
    np.savez(buf, inputs=rx.numpy(), labels=ry.numpy())
    archive = PRIVATE / 'repair.npz'
    if archive.exists():
        assert archive.read_bytes() == buf.getvalue()
    else:
        archive.write_bytes(buf.getvalue())
    manifest = dict(dataset='FashionMNIST', dataset_sha256=hashes, config=CONFIG,
                    train_indices=train, validation_indices=val, repair_indices=repair,
                    undersampled_indices={str(k):v for k,v in subsets.items()}, test='official 10000',
                    repair_sha256=mnist.sha(archive))
    path = PRIVATE / 'manifest.json'
    if path.exists():
        assert read(path) == manifest
    else:
        mnist.write_json(path, manifest)
    mnist.OUT = OUT
    validation = mnist.data_for(val, ds)
    for name, ids in [('BASE', train)] + [(f'US1_{t}', subsets[t]) for t in TARGETS]:
        data = mnist.data_for(ids, ds)
        for seed in SEEDS:
            info = mnist.train(seed, name, data, validation)
            base = OUT / str(seed) / 'BASE'
            assert read(base/'training.json')['initialization_sha256'] == info['initialization_sha256']
            if name == 'BASE':
                derived = OUT / str(seed) / 'BIAS_9'
                derived.mkdir(parents=True, exist_ok=True)
                src = torch.load(base/'model.pt', map_location='cpu', weights_only=True)
                src['classifier.bias'][9] += CONFIG['bias_shift']
                dst = derived/'model.pt'
                if dst.exists():
                    prev = torch.load(dst, map_location='cpu', weights_only=True)
                    assert all(torch.equal(prev[k], v) for k,v in src.items())
                else:
                    torch.save(src, dst)
                    dst.chmod(0o444)
                mnist.write_json(derived/'training.json', dict(seed=seed, source_sha256=info['sha256'],
                                edit='classifier.bias[9] -= 3.0', sha256=mnist.sha(dst)))
    print('Prepared all paired sources', flush=True)


if __name__ == '__main__':
    prepare()

"""Train three paired small-MLP seeds without touching the official test set."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import torch
from torch import nn
from torchvision.datasets import MNIST

from train import load_splits
from train_small_models import MLP32

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
OUT = HERE / 'checkpoints'
CONFIG = json.loads((HERE / 'config.json').read_text())


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n')


def indices():
    frozen = json.loads((ROOT / 'harness_private/manifest.json').read_text())
    result = {}
    for variant, fraction in [('BASE', 1.0), ('US1', CONFIG['us1_digit_7_fraction'])]:
        splits = load_splits({'seed': CONFIG['split_seed'], 'validation_fraction': CONFIG['validation_fraction'],
                              'keep_fraction_by_digit': {'7': fraction}})
        assert splits['validation'].indices == frozen['validation_indices']
        assert splits['repair'].indices == frozen['repair_indices']
        assert set(splits['train'].indices) <= set(frozen['train_indices'])
        if variant == 'BASE': assert splits['train'].indices == frozen['train_indices']
        result[variant] = splits['train'].indices
    assert len(result['US1']) < len(result['BASE'])
    return result, frozen


def data_for(ids, all_data):
    ids = torch.tensor(ids, dtype=torch.long)
    return (all_data.data[ids].float().unsqueeze(1).div_(255), all_data.targets[ids].long())


@torch.inference_mode()
def score(model, data):
    model.eval()
    x, y = data
    correct = 0
    for start in range(0, len(y), 1024):
        correct += int((model(x[start:start+1024]).argmax(1) == y[start:start+1024]).sum())
    return correct / len(y)


def train(seed, variant, train_data, validation_data):
    folder = OUT / str(seed) / variant
    checkpoint, metrics = folder / 'model.pt', folder / 'training.json'
    if checkpoint.exists() or metrics.exists():
        if not (checkpoint.exists() and metrics.exists()): raise RuntimeError('Partial checkpoint: ' + str(folder))
        old = json.loads(metrics.read_text())
        if old['sha256'] != sha(checkpoint): raise RuntimeError('Checkpoint changed: ' + str(checkpoint))
        print('REUSE', seed, variant, flush=True)
        return old
    folder.mkdir(parents=True, exist_ok=True)
    init_seed = seed
    shuffle_seed = seed + 100000
    torch.manual_seed(init_seed)
    model = MLP32()
    init_hash = hashlib.sha256(b''.join(v.detach().numpy().tobytes() for v in model.state_dict().values())).hexdigest()
    shuffle = torch.Generator().manual_seed(shuffle_seed)
    opt = torch.optim.Adam(model.parameters(), lr=CONFIG['learning_rate'])
    loss_fn = nn.CrossEntropyLoss()
    x, y = train_data
    best = -1.0
    best_epoch = 0
    history = []
    for epoch in range(1, CONFIG['epochs']+1):
        model.train()
        order = torch.randperm(len(y), generator=shuffle)
        for batch in order.split(CONFIG['batch_size']):
            opt.zero_grad(set_to_none=True)
            loss = loss_fn(model(x[batch]), y[batch])
            loss.backward()
            opt.step()
        val = score(model, validation_data)
        history.append({'epoch': epoch, 'validation_accuracy': val})
        print('TRAIN', seed, variant, epoch, round(val, 5), flush=True)
        if val > best:
            best, best_epoch = val, epoch
            torch.save({k: v.detach().cpu().clone() for k, v in model.state_dict().items()}, checkpoint)
    record = {'seed': seed, 'variant': variant, 'initialization_seed': init_seed,
              'initialization_sha256': init_hash, 'training_shuffle_seed': shuffle_seed,
              'undersampling_seed': CONFIG['undersampling_seed'], 'training_count': len(y),
              'best_epoch': best_epoch, 'best_validation_accuracy': best, 'history': history,
              'sha256': sha(checkpoint)}
    write_json(metrics, record)
    checkpoint.chmod(0o444)
    return record


def prepare():
    torch.set_num_threads(4)
    assert CONFIG['seeds'] == [1001, 2002, 3003]
    selected, frozen = indices()
    source = MNIST(ROOT / 'data', train=True, download=False)
    val = data_for(frozen['validation_indices'], source)
    training = {variant: data_for(ids, source) for variant, ids in selected.items()}
    for seed in CONFIG['seeds']:
        base = train(seed, 'BASE', training['BASE'], val)
        us1 = train(seed, 'US1', training['US1'], val)
        assert base['initialization_sha256'] == us1['initialization_sha256']
        folder = OUT / str(seed) / 'BIAS'
        path, meta = folder/'model.pt', folder/'training.json'
        if path.exists() or meta.exists():
            if not (path.exists() and meta.exists()): raise RuntimeError('Partial bias checkpoint')
            info = json.loads(meta.read_text())
            if sha(path) != info['sha256']: raise RuntimeError('Bias checkpoint changed')
            continue
        folder.mkdir(parents=True, exist_ok=True)
        state = torch.load(OUT/str(seed)/'BASE/model.pt', map_location='cpu', weights_only=True)
        derived = {k: v.clone() for k, v in state.items()}
        derived['classifier.bias'][7] += CONFIG['bias_shift']
        assert all(torch.equal(state[k], derived[k]) for k in state if k != 'classifier.bias')
        torch.save(derived, path)
        write_json(meta, {'seed': seed, 'variant': 'BIAS', 'source_sha256': base['sha256'],
                          'sha256': sha(path), 'controller_edit': 'classifier.bias[7] += -3.0'})
        path.chmod(0o444)
    write_json(HERE/'split_hashes.json', {'train_indices_sha256': hashlib.sha256(json.dumps(frozen['train_indices']).encode()).hexdigest(),
        'validation_indices_sha256': hashlib.sha256(json.dumps(frozen['validation_indices']).encode()).hexdigest(),
        'repair_indices_sha256': hashlib.sha256(json.dumps(frozen['repair_indices']).encode()).hexdigest(),
        'US1_indices_sha256': hashlib.sha256(json.dumps(selected['US1']).encode()).hexdigest(),
        'frozen_manifest_sha256': sha(ROOT/'harness_private/manifest.json'),
        'repair_npz_sha256': sha(ROOT/'harness_private/repair.npz')})


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('command', choices=['prepare']); p.parse_args()
    prepare()

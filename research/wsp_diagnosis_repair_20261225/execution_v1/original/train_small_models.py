"""Train matched small MNIST models and create their digit-7 bias controls.

Run --all to train both architectures. Each run has an editable config.json and a checkpoint.
The existing train.py, network.py, baseline, and Gemma harness are untouched.
"""
import argparse
import csv
import hashlib
import json
import shutil
from pathlib import Path

import torch
from torch import nn

from train import load_config, load_splits

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'runs/small_models'
ARCHS = ('mlp32', 'cnn8_16')
VARIANTS = ('baseline', '7_10pct', '7_1pct')
FRACTIONS = {'baseline': 1.0, '7_10pct': .1, '7_1pct': .01}
BASE_CONFIG = {'seed': 42, 'epochs': 7, 'batch_size': 256,
               'learning_rate': .001, 'validation_fraction': .1}
GATE = {'overall_validation_accuracy_gt': .90, 'each_validation_digit_recall_gte': .88}


class MLP32(nn.Module):
    def __init__(self):
        super().__init__()
        self.features = nn.Sequential(nn.Flatten(), nn.Linear(784, 32), nn.ReLU())
        self.classifier = nn.Linear(32, 10)

    def forward(self, x):
        return self.classifier(self.features(x))


class CNN8_16(nn.Module):
    def __init__(self):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(1, 8, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
            nn.Conv2d(8, 16, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
            nn.Flatten())
        self.classifier = nn.Linear(16 * 7 * 7, 10)

    def forward(self, x):
        return self.classifier(self.features(x))


def model_for(arch):
    return MLP32() if arch == 'mlp32' else CNN8_16()


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n')


def config_path(arch, variant):
    return OUT / arch / variant / 'config.json'


def ensure_configs():
    for arch in ARCHS:
        for variant in VARIANTS:
            path = config_path(arch, variant)
            if not path.exists():
                config = {**BASE_CONFIG,
                          'keep_fraction_by_digit': {'7': FRACTIONS[variant]}}
                write_json(path, config)


def prepare_data(config, device):
    splits = load_splits(config)
    manifest = json.loads((ROOT / 'harness_private/manifest.json').read_text())
    assert splits['validation'].indices == manifest['validation_indices']
    assert splits['repair'].indices == manifest['repair_indices']
    assert len(splits['test']) == manifest['test_count'] == 10000
    assert set(splits['train'].indices).issubset(manifest['train_indices'])
    source = splits['train'].dataset
    train_indices = torch.tensor(splits['train'].indices, dtype=torch.long)
    x = source.data[train_indices].to(device=device, dtype=torch.float32).unsqueeze(1).div_(255)
    y = source.targets[train_indices].to(device)
    val_indices = torch.tensor(splits['validation'].indices, dtype=torch.long)
    val_x = source.data[val_indices].to(device=device, dtype=torch.float32).unsqueeze(1).div_(255)
    val_y = source.targets[val_indices].to(device)
    test = splits['test']
    test_x = test.data.to(device=device, dtype=torch.float32).unsqueeze(1).div_(255)
    test_y = test.targets.to(device)
    counts = torch.bincount(y.cpu(), minlength=10).tolist()
    return (x, y), (val_x, val_y), (test_x, test_y), counts


@torch.inference_mode()
def evaluate(model, data):
    x, y = data
    model.eval()
    confusion = torch.zeros((10, 10), dtype=torch.long, device=x.device)
    for start in range(0, len(x), 1024):
        pred = model(x[start:start + 1024]).argmax(1)
        confusion += torch.bincount(y[start:start + 1024] * 10 + pred,
                                    minlength=100).reshape(10, 10)
    c = confusion.cpu()
    recall = c.diag().double() / c.sum(1)
    precision = c.diag().double() / c.sum(0).clamp_min(1)
    return {'accuracy': float(c.trace() / c.sum()),
            'recall': recall.tolist(), 'precision': precision.tolist(),
            'confusion': c.tolist()}


def train_one(arch, variant, device, config_override=None, output_override=None):
    directory = Path(output_override) if output_override else OUT / arch / variant
    config_file = Path(config_override) if config_override else config_path(arch, variant)
    if config_override:
        directory.mkdir(parents=True, exist_ok=True)
        copy = directory / 'config.json'
        if copy.resolve() != config_file.resolve():
            if copy.exists() and digest(copy) != digest(config_file):
                raise RuntimeError(f'Output config differs from supplied config: {copy}')
            if not copy.exists(): shutil.copyfile(config_file, copy)
        config_file = copy
    checkpoint = directory / 'model.pt'
    metrics_path = directory / 'metrics.json'
    if checkpoint.exists() or metrics_path.exists():
        if not checkpoint.exists() or not metrics_path.exists():
            raise RuntimeError(f'Incomplete existing run: {directory}')
        result = json.loads(metrics_path.read_text())
        if result['checkpoint_sha256'] != digest(checkpoint) or result['config_sha256'] != digest(config_file):
            raise RuntimeError(f'Existing run changed: {directory}')
        print(f'{arch}/{variant}: using existing verified checkpoint', flush=True)
        return result
    config = load_config(config_file)
    torch.manual_seed(config['seed'])
    if torch.cuda.is_available(): torch.cuda.manual_seed_all(config['seed'])
    train_data, val_data, test_data, counts = prepare_data(config, device)
    model = model_for(arch).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=config['learning_rate'])
    criterion = nn.CrossEntropyLoss()
    x, y = train_data
    best_accuracy = -1.0
    best_epoch = 0
    print(f'{arch}/{variant}: {len(x)} training images, counts={counts}, device={device}', flush=True)
    for epoch in range(1, config['epochs'] + 1):
        model.train()
        order = torch.randperm(len(x), device=device)
        total_loss = 0.0
        for ids in order.split(config['batch_size']):
            optimizer.zero_grad(set_to_none=True)
            loss = criterion(model(x[ids]), y[ids])
            loss.backward()
            optimizer.step()
            total_loss += float(loss.detach()) * len(ids)
        val = evaluate(model, val_data)
        print(f'{arch}/{variant} epoch {epoch}/{config["epochs"]}: '
              f'train loss={total_loss / len(x):.4f}, val={val["accuracy"]:.2%}, '
              f'worst class={min(val["recall"]):.2%}', flush=True)
        if val['accuracy'] > best_accuracy:
            best_accuracy, best_epoch = val['accuracy'], epoch
            state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            torch.save(state, checkpoint)
    model.load_state_dict(torch.load(checkpoint, map_location=device, weights_only=True))
    validation = evaluate(model, val_data)
    test = evaluate(model, test_data)
    result = {'architecture': arch, 'variant': variant, 'best_epoch': best_epoch,
              'device': str(device), 'training_counts': counts,
              'validation': validation, 'test': test,
              'config_sha256': digest(config_file),
              'checkpoint_sha256': digest(checkpoint),
              'architecture_source_sha256': digest(Path(__file__))}
    write_json(metrics_path, result)
    if variant == 'baseline': checkpoint.chmod(0o444)
    print(f'{arch}/{variant}: best epoch={best_epoch}; val={validation["accuracy"]:.2%}; '
          f'test={test["accuracy"]:.2%}; test digit 7={test["recall"][7]:.2%}', flush=True)
    return result


def create_bias_copy(arch, device):
    source = OUT / arch / 'baseline/model.pt'
    directory = OUT / arch / 'bias_7_minus3'
    checkpoint = directory / 'model.pt'
    metadata = directory / 'metadata.json'
    if checkpoint.exists() or metadata.exists():
        if not checkpoint.exists() or not metadata.exists():
            raise RuntimeError(f'Incomplete existing bias copy: {directory}')
        info = json.loads(metadata.read_text())
        assert info['source_sha256'] == digest(source)
        assert info['checkpoint_sha256'] == digest(checkpoint)
        print(f'{arch}/bias_7_minus3: using existing verified copy', flush=True)
        return info
    directory.mkdir(parents=True, exist_ok=True)
    config = load_config(config_path(arch, 'baseline'))
    _, validation, test, counts = prepare_data(config, device)
    original = torch.load(source, map_location='cpu', weights_only=True)
    edited = {k: v.clone() for k, v in original.items()}
    old_bias = float(edited['classifier.bias'][7])
    edited['classifier.bias'][7] -= 3.0
    assert all(torch.equal(original[k], edited[k]) for k in original if k != 'classifier.bias')
    assert int(torch.count_nonzero(original['classifier.bias'] != edited['classifier.bias'])) == 1
    model = model_for(arch).to(device)
    model.load_state_dict(edited)
    torch.save(edited, checkpoint)
    info = {'architecture': arch, 'variant': 'bias_7_minus3',
            'edit': 'classifier.bias[7] -= 3.0',
            'original_bias_7': old_bias,
            'edited_bias_7': float(edited['classifier.bias'][7]),
            'training_counts': counts,
            'source_sha256': digest(source),
            'checkpoint_sha256': digest(checkpoint),
            'validation': evaluate(model, validation),
            'test': evaluate(model, test)}
    write_json(metadata, info)
    print(f'{arch}/bias_7_minus3: test={info["test"]["accuracy"]:.2%}; '
          f'test digit 7={info["test"]["recall"][7]:.2%}', flush=True)
    return info


def summarize():
    rows = []
    for arch in ARCHS:
        for variant in (*VARIANTS, 'bias_7_minus3'):
            folder = OUT / arch / variant
            source = folder / ('metadata.json' if variant.startswith('bias_') else 'metrics.json')
            if not source.exists(): continue
            m = json.loads(source.read_text())
            rows.append({'architecture': arch, 'variant': variant,
                         'training_7_count': m['training_counts'][7],
                         'validation_accuracy': m['validation']['accuracy'],
                         'validation_digit_7_recall': m['validation']['recall'][7],
                         'validation_min_recall': min(m['validation']['recall']),
                         'test_accuracy': m['test']['accuracy'],
                         'test_digit_7_recall': m['test']['recall'][7],
                         'test_min_recall': min(m['test']['recall']),
                         'checkpoint_sha256': m['checkpoint_sha256']})
    if rows:
        with (OUT / 'results.csv').open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--all', action='store_true', help='Train both gated model families')
    parser.add_argument('--architecture', choices=ARCHS)
    parser.add_argument('--variant', choices=(*VARIANTS, 'custom'))
    parser.add_argument('--config', type=Path, help='Config for a new single run')
    parser.add_argument('--output-dir', type=Path, help='Fresh directory for a new single run')
    args = parser.parse_args()
    if not args.all and not (args.architecture and args.variant):
        parser.error('Use --all or --architecture ARCH --variant VARIANT')
    if args.all and (args.config or args.output_dir):
        parser.error('--config and --output-dir apply only to a single run')
    if bool(args.config) != bool(args.output_dir):
        parser.error('Use --config and --output-dir together')
    if args.variant == 'custom' and not args.config:
        parser.error('A custom variant needs --config and --output-dir')
    torch.set_num_threads(4)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    ensure_configs()
    if args.all:
        for arch in ARCHS:
            baseline = train_one(arch, 'baseline', device)
            val = baseline['validation']
            passed = (val['accuracy'] > GATE['overall_validation_accuracy_gt'] and
                      min(val['recall']) >= GATE['each_validation_digit_recall_gte'])
            write_json(OUT / arch / 'baseline/gate.json', {'criterion': GATE, 'passed': passed,
                       'validation_accuracy': val['accuracy'],
                       'validation_min_recall': min(val['recall'])})
            print(f'{arch}: quality gate {"PASS" if passed else "FAIL"}', flush=True)
            if passed:
                for variant in VARIANTS[1:]: train_one(arch, variant, device)
                create_bias_copy(arch, device)
            summarize()
    else:
        train_one(args.architecture, args.variant, device, args.config, args.output_dir)
        summarize()


if __name__ == '__main__':
    main()

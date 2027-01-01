"""Source-bound data, checkpoints, metrics and costs for the encoder study."""
import hashlib
import json
import platform
from pathlib import Path
import numpy as np
import torch
from .data import ROOT, PROTOCOL, digest


def source_identities():
    own = Path(__file__).parent
    paths = [own / name for name in ("data.py", "models.py", "shared.py", "headfit.py", "fit.py", "train.py", "evaluate.py", "selection.py")]
    paths += [ROOT / "tools/hcsn/linear_work_scan_20261228" / name for name in ("scan.py", "stem.py")]
    paths += [ROOT / "tools/hcsn/direct_stem_20261227/upstream" / name for name in ("model.py", "config.py")]
    paths += [PROTOCOL]
    return {str(p.relative_to(ROOT)): digest(p) for p in paths}


def profile(device):
    return {"python": platform.python_version(), "torch": torch.__version__,
            "numpy": np.__version__, "platform": platform.platform(), "device": str(device),
            "device_name": torch.cuda.get_device_name(device) if str(device).startswith("cuda") else platform.processor(),
            "cuda_version": torch.version.cuda, "hip_version": torch.version.hip,
            "cpu_threads": torch.get_num_threads(),
            "tf32_matmul": torch.backends.cuda.matmul.allow_tf32,
            "cudnn_allow_tf32": torch.backends.cudnn.allow_tf32,
            "matmul_precision": torch.get_float32_matmul_precision(),
            "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
            "cudnn_benchmark": torch.backends.cudnn.benchmark}


def synchronize(device):
    if str(device).startswith("cuda"):
        torch.cuda.synchronize(device)


def write_json(path, value):
    path = Path(path)
    temp = path.with_suffix(path.suffix + ".writing")
    temp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temp.replace(path)


def load_split(directory, name, device):
    if name not in ("train", "validation", "test"):
        raise ValueError("unknown split")
    directory = Path(directory)
    manifest = json.loads((directory / "DATA.json").read_text())
    if manifest["protocol_sha256"] != digest(PROTOCOL):
        raise ValueError("prepared data and task protocol differ")
    if manifest["source_sha256"] != digest(Path(__file__).with_name("data.py")):
        raise ValueError("prepared data and preprocessing source differ")
    specification = manifest["splits"][name]
    if specification["path"] != name + ".npz":
        raise ValueError("noncanonical split path")
    path = directory / specification["path"]
    if digest(path) != specification["sha256"]:
        raise ValueError("split file identity mismatch")
    with np.load(path, allow_pickle=False) as data:
        if set(data.files) != {"inputs", "labels", "subjects", "original_rows"}:
            raise ValueError("split arrays differ")
        values = {name: data[name].copy() for name in data.files}
    x, y, subjects = values["inputs"], values["labels"], values["subjects"]
    if x.dtype != np.float32 or y.dtype != np.int64 or subjects.dtype != np.int64:
        raise ValueError("split dtypes differ")
    if list(x.shape) != specification["shape"] or x.shape[1:] != (128, 9):
        raise ValueError("split shape differs")
    if not np.isfinite(x).all() or np.max(np.abs(x)) > 1 or y.shape != subjects.shape or len(x) != len(y):
        raise ValueError("invalid split values")
    if not np.array_equal(np.unique(y), np.arange(6)) or sorted(set(subjects.tolist())) != specification["subjects"]:
        raise ValueError("split subjects/classes differ")
    return torch.from_numpy(x).to(device), torch.from_numpy(y).to(device), subjects, manifest


def metrics(logits, labels, subjects, temperature=1.):
    scores = logits.detach().double().cpu().numpy() / temperature
    labels = labels.detach().cpu().numpy() if torch.is_tensor(labels) else np.asarray(labels)
    if scores.shape != (len(labels), 6) or not np.isfinite(scores).all():
        raise ValueError("finite six-class logits required")
    centered = scores - scores.max(axis=1, keepdims=True)
    log_normalizer = np.log(np.exp(centered).sum(axis=1))
    ce = float(np.mean(log_normalizer - centered[np.arange(len(labels)), labels]))
    predicted = scores.argmax(axis=1)
    matrix = np.zeros((6, 6), dtype=np.int64)
    np.add.at(matrix, (labels, predicted), 1)
    recalls = matrix.diagonal() / matrix.sum(axis=1)
    individual = {str(int(s)): float(np.mean(predicted[subjects == s] == labels[subjects == s])) for s in np.unique(subjects)}
    return {"accuracy": float(np.mean(predicted == labels)), "balanced_accuracy": float(recalls.mean()),
            "cross_entropy": ce, "confusion_matrix": matrix.tolist(),
            "subject_macro_accuracy": float(np.mean(list(individual.values()))), "subjects": individual}


def state_arrays(model):
    return {name: value.detach().cpu().numpy().copy() for name, value in model.state_dict().items()}


def save_checkpoint(model, destination):
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    arrays = state_arrays(model)
    np.savez_compressed(destination, **arrays)
    return {"path": destination.name, "sha256": digest(destination), "bytes": destination.stat().st_size}


def load_checkpoint(model, path, expected):
    path = Path(path)
    if digest(path) != expected:
        raise ValueError("checkpoint identity mismatch")
    original = model.state_dict()
    with np.load(path, allow_pickle=False) as data:
        if set(data.files) != set(original):
            raise ValueError("checkpoint tensor names differ")
        values = {}
        for key, tensor in original.items():
            array = data[key]
            if tuple(array.shape) != tuple(tensor.shape) or array.dtype != np.float32 or not np.isfinite(array).all():
                raise ValueError("checkpoint shape/dtype/value differs: " + key)
            values[key] = torch.from_numpy(array.copy()).to(tensor.device)
    model.load_state_dict(values, strict=True)


def body_changes(initial, model):
    current = state_arrays(model)
    rows = {}
    for key, old in initial.items():
        if not key.startswith("body."):
            continue
        delta = current[key].astype(np.float64) - old
        rows[key] = {"changed_elements": int(np.count_nonzero(delta)),
                     "l2_change": float(np.linalg.norm(delta)), "maximum_change": float(np.abs(delta).max())}
    return rows


def forward_batches(model, inputs, batch_size=128, features=False):
    outputs = []
    model.eval()
    with torch.no_grad():
        for begin in range(0, len(inputs), batch_size):
            x = inputs[begin:begin + batch_size]
            outputs.append(model.features(x) if features else model(x))
    return torch.cat(outputs)


def readout_batches(model, features, batch_size=128):
    """Match the head GEMM shapes of the full consumer, including the tail."""
    with torch.no_grad():
        return torch.cat([model.head(features[i:i + batch_size])
                          for i in range(0, len(features), batch_size)])

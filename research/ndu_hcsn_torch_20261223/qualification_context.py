"""Load only the previously qualified x/id path and exact frozen model snapshots."""
import importlib
import importlib.metadata
import hashlib
import importlib.util
import os
from pathlib import Path
import platform
import sys
import time
from types import SimpleNamespace

SEEDS = (1103, 2207, 3301)
ARMS = ("phase_fixed", "phase_trainable")
MODEL_KEYS = tuple((seed, arm, 4) for seed in SEEDS for arm in ARMS)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load(training, original, output):
    started = time.perf_counter()
    root = Path(__file__).resolve().parent.parent
    forward_dir = root/"ndu_hcsn_vectorized_20261223"
    load_module("records", forward_dir/"records.py")
    loader = load_module("ndu_torch_original_forward_inputs", forward_dir/"inputs.py")
    reference_output = Path(output)/"reference_inputs"
    reference_output.mkdir()
    original_context = loader.load_context(training, original, reference_output)
    load_module("backward", forward_dir/"backward.py")
    phase = load_module("ndu_torch_phase_initial", Path(__file__).parent/"phase_initial.py")
    torch = phase.torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    if torch.get_num_threads() != 1 or torch.get_num_interop_threads() != 1:
        raise ValueError("Observed Torch CPU thread configuration differs")
    selected = {key: original_context.models[key] for key in MODEL_KEYS}
    context = SimpleNamespace(torch=torch, phase=phase, original_context=original_context,
        loader=loader, scalar=original_context.scalar, candidate=original_context.candidate,
        bridge=original_context.bridge, models=selected, x=original_context.x[:8],
        ids=original_context.ids[:8],
        setup_seconds=dict(original_context.setup_seconds,
                           torch_qualification_context_total=time.perf_counter()-started))
    context.before = unchanged_identity(context)
    return context


def unchanged_identity(context):
    return dict(input_models=context.loader.fingerprints(context.original_context),
                scalar_physics=context.scalar.network.signature(),
                candidate_physics=context.candidate.network.signature(),
                captured_candidate_physics=context.candidate.signature)


def environment(context):
    torch = context.torch
    packages = {}
    for name in ("numpy", "scipy", "mpmath", "torch", "threadpoolctl"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    actual_modules = {}
    for name in ("numpy", "scipy", "mpmath", "torch"):
        module = importlib.import_module(name)
        origin = Path(module.__file__)
        raw = origin.read_bytes()
        actual_modules[name] = dict(version=str(getattr(module, "__version__", "unavailable")),
            module_file=origin.name, module_file_bytes=len(raw),
            module_file_sha256=hashlib.sha256(raw).hexdigest())
    observed = None
    try:
        from threadpoolctl import threadpool_info
        observed = threadpool_info()
        for item in observed:
            if item.get("filepath"):
                item["filepath"] = Path(item["filepath"]).name
    except ImportError:
        pass
    cpu = None
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    return dict(python=platform.python_version(), platform=platform.platform(),
        machine=platform.machine(), cpu_model=cpu, available_cpu_count=os.cpu_count(),
        affinity=sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
        package_versions=packages, actual_modules=actual_modules,
        actual_torch_version=str(torch.__version__),
        torch_compiled_cuda=torch.version.cuda, computation_device="cpu",
        torch_threads=torch.get_num_threads(), torch_interop_threads=torch.get_num_interop_threads(),
        deterministic_algorithms=torch.are_deterministic_algorithms_enabled(),
        cpu_autocast_enabled=bool(torch.is_autocast_enabled("cpu")),
        requested_threads={name: os.environ.get(name) for name in
                           ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
        observed_threadpools=observed)


def model_identities(context):
    return dict(source_input=context.original_context.identities,
        selected_model_keys=[list(key) for key in MODEL_KEYS],
        selected_original_train_ids=context.ids.tolist(),
        decoded_dataset_keys=["x", "id"],
        no_labels_targets_validation_or_test_decoded=True,
        numeric_batch_prefixes=[1, 8], fd_prefix=2, structure_prefix=4)

"""Inspect the actual controlled numerical profile before private model work."""
import hashlib
import os
from pathlib import Path
import platform
import sys


def file_pin(path):
    p = Path(path).resolve()
    raw = p.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def configure_and_read():
    if sys.byteorder != 'little' or any(os.environ.get(k) != '1' for k in
            ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS')):
        raise ValueError('qualified little-endian single CPU thread environment')
    if os.environ.get('CUBLAS_WORKSPACE_CONFIG') != ':4096:8':
        raise ValueError('prespecified deterministic CUBLAS workspace before Torch import')
    if not sys.dont_write_bytecode:
        raise ValueError('owned Python -B required')
    import numpy as np
    import torch
    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise ValueError('one actually allocated qualified CUDA GPU')
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.cuda.set_device(0)
    torch.cuda.synchronize()
    properties = torch.cuda.get_device_properties(0)
    return dict(schema='hepta-scalenet-controlled-numeric-profile-v1',
        python=platform.python_version(), python_executable=file_pin(sys.executable),
        machine=platform.machine(), numpy=np.__version__,
        numpy_binary=file_pin(np._core._multiarray_umath.__file__),
        torch=str(torch.__version__), torch_binary=file_pin(torch._C.__file__),
        torch_config_sha256=hashlib.sha256(torch.__config__.show().encode()).hexdigest(),
        cuda_runtime=torch.version.cuda, cudnn=torch.backends.cudnn.version(),
        gpu_name=properties.name, compute_capability=[properties.major, properties.minor],
        gpu_memory_bytes=properties.total_memory, deterministic_algorithms=True,
        cublas_workspace=':4096:8', allow_tf32=False, cpu_threads=1,
        cpu_interop_threads=1, no_amp=True,
        driver_and_provider_identity_must_be_bound_by_outer_smoke=True,
        original_private_assets_or_model_executed=False)


if __name__ == '__main__':
    import json
    print(json.dumps(configure_and_read(), sort_keys=True, allow_nan=False))

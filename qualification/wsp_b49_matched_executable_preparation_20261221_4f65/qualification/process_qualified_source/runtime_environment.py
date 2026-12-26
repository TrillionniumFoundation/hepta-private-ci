"""Pinned CPU numerical configuration, without tensor arithmetic."""
import ctypes
import importlib.metadata as metadata
from pathlib import Path
import sys
import matched_io as io


def configure(protocol, arm):
    expected = protocol["environment"]
    io.need(sys.version == expected["python"], "frozen Python version")
    io.need(str(Path(sys.executable).resolve()) == protocol["dependency_pins"]["python"]["path"], "interpreter path")
    sys.path[:0] = [protocol["torch_site"], protocol["clarabel_site"]]
    import numpy as np
    import threadpoolctl
    io.need(np.__version__ == expected["numpy"], "frozen NumPy")
    modules = {"numpy": np}
    native = {"numpy_core": Path(np._core._multiarray_umath.__file__)}
    if arm == "direct":
        import scipy
        import scipy.sparse
        import clarabel
        io.need(scipy.__version__ == expected["scipy"] and clarabel.__version__ == expected["clarabel"], "frozen direct solver")
        modules.update(scipy=scipy, sparse=scipy.sparse, clarabel=clarabel)
        native.update(clarabel_init=Path(clarabel.__file__),
                      clarabel_ELF=Path(protocol["clarabel_site"])/"clarabel/clarabel.abi3.so")
    elif arm == "bp":
        import torch
        io.need(torch.__version__ == expected["torch"] and torch.version.cuda is None, "frozen CPU-only Torch")
        torch.set_num_threads(1); torch.set_num_interop_threads(1)
        torch.set_default_dtype(torch.float64); torch.use_deterministic_algorithms(True)
        modules["torch"] = torch
        native.update(torch_init=Path(torch.__file__), torch_C=Path(torch._C.__file__),
                      torch_cpu=Path(protocol["torch_site"])/"torch/lib/libtorch_cpu.so")
    else:
        io.need(arm == "verify", "known numeric stage")
    for name, path in native.items():
        frozen = protocol["dependency_pins"][name]
        io.need(str(path.resolve()) == str(Path(frozen["path"]).resolve()) and
                io.file_pin(path) == {k:frozen[k] for k in ("bytes","sha256")}, "actual numerical library pin")
    threadpoolctl.threadpool_limits(limits=1)
    pools = threadpoolctl.threadpool_info()
    io.need(all(x["num_threads"] == 1 for x in pools), "single numerical thread")
    libc = ctypes.CDLL(None)
    io.need(libc.fegetround() == 0, "round-to-nearest fenv")
    actual = {"python":sys.version,"numpy":np.__version__,"threadpoolctl":metadata.version("threadpoolctl"),
              "threadpools":pools,"arm":arm,"rounding":libc.fegetround(),"CUDA_used":False}
    if arm == "bp":
        actual.update(torch=modules["torch"].__version__,torch_threads=modules["torch"].get_num_threads(),
                      torch_interop_threads=modules["torch"].get_num_interop_threads(),
                      deterministic_algorithms=modules["torch"].are_deterministic_algorithms_enabled())
    if arm == "direct":
        actual.update(scipy=modules["scipy"].__version__,clarabel=modules["clarabel"].__version__)
    return modules, actual


def final_check():
    import threadpoolctl
    io.need(ctypes.CDLL(None).fegetround() == 0, "fenv unchanged")
    io.need(all(x["num_threads"] == 1 for x in threadpoolctl.threadpool_info()), "thread counts unchanged")

"""Execute the five original files with their real SciPy and CPU Torch dependencies."""
from pathlib import Path
from hashlib import sha256
import json
import os
import platform
import sys
import time
import unittest

COMMIT="cd7b07de328be75f9cf33b5c9ad877f31026e529"
PINS={
    "tools/hcsn/direct_stem_20261227/__init__.py": "ca75a155f355a7ec3ac6484fc2621089d977007d71f94a23adba49c063a48eeb",
    "tools/hcsn/direct_stem_20261227/upstream/__init__.py": "b52478f9ea218c2334c2a1ecd29cd6fcb87e18d2888985fc7dcce9f3b01f5bc0",
    "tools/hcsn/direct_stem_20261227/upstream/config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
    "tools/hcsn/direct_stem_20261227/upstream/model.py": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
    "tools/hcsn/direct_stem_20261227/test_long_duration.py": "14cf9b1f9bf22612c7dd3c77f2a77d36c71acab10eaf8a69abab650afbc09d0c"
}
TEST="tools.hcsn.direct_stem_20261227.test_long_duration"


def verify(root):
    for rel,expected in PINS.items():
        p=root/rel
        if p.resolve()!=p or sha256(p.read_bytes()).hexdigest()!=expected:
            raise ValueError(rel)


def run(root):
    verify(root)
    sys.path.insert(0,str(root))
    os.environ.update(CUDA_VISIBLE_DEVICES="",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",OMP_NUM_THREADS="1")
    import numpy
    import torch
    import scipy
    from scipy.optimize import brentq
    from scipy.linalg import expm
    torch.set_num_threads(1)
    torch.manual_seed(29122026)
    suite=unittest.defaultTestLoader.loadTestsFromName(TEST)
    for name in [TEST,TEST.rsplit(".",1)[0]+".upstream.model",TEST.rsplit(".",1)[0]+".upstream.config"]:
        if Path(sys.modules[name].__file__).resolve()!=root/(name.replace(".","/")+".py"):
            raise RuntimeError("shadowed source")
    if suite.countTestCases()!=4:
        raise RuntimeError("expected four test methods")
    started=time.monotonic()
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    verify(root)
    status=dict(commit=COMMIT,sources=PINS,python=platform.python_version(),numpy=numpy.__version__,
                scipy=scipy.__version__,torch=str(torch.__version__),threads=torch.get_num_threads(),
                seed=29122026,seconds=time.monotonic()-started,suite=TEST,tests=result.testsRun,
                skips=len(result.skipped),errors=len(result.errors),failures=len(result.failures),
                expected=len(result.expectedFailures),unexpected=len(result.unexpectedSuccesses),
                passed=result.wasSuccessful() and not result.skipped and not result.expectedFailures,
                cpu=True,optimizer=False,github_actions=False)
    print(json.dumps(status,sort_keys=True))
    return status["passed"]


if __name__=="__main__":
    sys.exit(0 if run(Path(sys.argv[1]).resolve()) else 1)

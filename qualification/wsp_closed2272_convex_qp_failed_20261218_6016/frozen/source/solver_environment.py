"""Bind the local approximate solver image; this is not original-Actor migration."""
import hashlib, importlib.util, sys
from pathlib import Path
import numpy as np
import scipy
from scipy.linalg import expm  # import-only: binds both actual BLAS images
from scipy.optimize import linprog  # import-only; called only by conditional LP worker
from scipy.optimize._highspy import _core as core
from numeric_profile import observe as base_observe, RoundingGuard

MODULES=('numpy._core._multiarray_umath','scipy.optimize._linprog',
         'scipy.optimize._linprog_highs','scipy.optimize._linprog_util',
         'scipy.optimize._highspy._core','scipy.optimize._highspy._highs_wrapper',
         'scipy.optimize._highspy._highs_options')
def observe():
    profile=base_observe(np,scipy,RoundingGuard())
    modules={}
    for name in MODULES:
        p=Path(importlib.util.find_spec(name).origin);b=p.read_bytes()
        modules[name]={'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
    return {'schema':'hepta.closed2272-local-convex-solver-profile.v1',
        'numerical_profile':profile,'module_pins':modules,
        'bundled_HiGHS_version_constants':[core.HIGHS_VERSION_MAJOR,core.HIGHS_VERSION_MINOR,core.HIGHS_VERSION_PATCH],
        'python_invocation_executable':sys.executable,
        'scope':'Approximate convex QP and optional multiplier-search LP only. Feasibility/separation is proved with original F32/F64 words and exact rational arithmetic. No original-Actor platform-equivalence claim.'}

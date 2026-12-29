"""Use the original task NumPy profile. No installs, model imports or fallback."""
import importlib
from pathlib import Path
import platform
import sys
import time


def python_gate(guard, contract):
    guard.require(sys.flags.isolated and sys.flags.no_site, 'ISOLATED_NO_SITE')
    guard.require(sys.executable == contract['command_executable']
                  and str(Path(sys.executable).resolve(strict=True)) == contract['resolved_executable'],
                  'ORIGINAL_INTERPRETER_PATH')
    guard.checked_file(Path(contract['resolved_executable']), contract['executable_identity'], 64 << 20)
    guard.require(platform.python_version() == contract['original_numeric_profile']['python']
                  and platform.machine() == contract['original_numeric_profile']['machine'],
                  'ORIGINAL_PYTHON_AND_MACHINE')


def open_numpy(guard, here, raw, contract, counts):
    python_gate(guard, contract)
    guard.require('numpy' not in sys.modules and 'threadpoolctl' not in sys.modules
                  and not any(name == 'torch' or name.startswith('torch.') for name in sys.modules),
                  'NO_PRIOR_FRAMEWORK_OR_PROFILE_MODULE')
    site = Path(contract['site_root'])
    guard.require(site.resolve(strict=True) == site and site.is_dir(), 'EXPLICIT_OLD_SITE_ROOT')
    guard.load_checked_module('threadpoolctl', raw['reference/threadpoolctl.py'], here / 'reference/threadpoolctl.py')
    original = guard.load_checked_module('profile_reference_common', raw['reference/common.py'], here / 'reference/common.py')
    sys.path.append(str(site))
    start, cpu = time.monotonic(), time.process_time()
    counts['numpy_import_attempts'] += 1
    np = importlib.import_module('numpy')
    counts['numpy_imports'] += 1
    guard.require(Path(np.__file__).resolve(strict=True).is_relative_to(site / 'numpy'), 'EXPLICIT_NUMPY_ORIGIN')
    profile = original.numeric_profile(np)
    counts['numeric_profile_observations'] += 1
    guard.require(guard.json_bytes(profile) == guard.json_bytes(contract['original_numeric_profile']),
                  'EXACT_ORIGINAL_RECORDED_NUMERIC_PROFILE')
    guard.require(not any(name == 'torch' or name.startswith('torch.') for name in sys.modules), 'NO_TORCH')
    return np, original, {'profile': profile, 'numpy_file': str(Path(np.__file__).resolve()),
        'numpy_core_file': str(Path(np._core._multiarray_umath.__file__).resolve()),
        'dependency_import_wall_seconds': time.monotonic() - start,
        'dependency_import_CPU_seconds': time.process_time() - cpu,
        'scope': 'Original recorded NumPy profile; finite four-output GEMV capture is separately word-gated. No universal BLAS or new-bias equivalence claim.'}


def after(guard, np, original, contract, counts):
    python_gate(guard, contract)
    profile = original.numeric_profile(np)
    counts['numeric_profile_observations'] += 1
    guard.require(guard.json_bytes(profile) == guard.json_bytes(contract['original_numeric_profile']),
                  'ORIGINAL_NUMERIC_PROFILE_AFTER')
    guard.require(not any(name == 'torch' or name.startswith('torch.') for name in sys.modules), 'NO_TORCH_AFTER')
    return profile

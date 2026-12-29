"""Explicit source/process identity; no model or numerical kernel at import."""
from dataclasses import dataclass
import os
from pathlib import Path
import platform
import re
import sys
from reuse_dependencies import REFERENCE, REFERENCE_MANIFEST, verify_source

PROFILE = "hepta.ndu.fixed-hidden-law.exact-backup-reuse.completed-index.v1"
HERE = Path(__file__).resolve().parent
PYTHON = Path("/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3")
THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")
_ISSUED = {}


@dataclass(frozen=True, slots=True)
class Execution:
    source_manifest: str
    source_commit: str
    environment: tuple

    @property
    def key(self):
        return (PROFILE, self.source_manifest, self.source_commit, REFERENCE_MANIFEST, self.environment)


def environment():
    executable = str(Path(sys.executable).resolve())
    if (platform.python_implementation() != "CPython" or platform.python_version() != "3.12.16"
            or executable != str(PYTHON.resolve()) or sys.float_info.rounds != 1
            or os.environ.get("PYTHONDONTWRITEBYTECODE") != "1"
            or any(os.environ.get(k) != "1" for k in THREADS)):
        raise ValueError("The fixed local CPython executable, version and thread environment are required")
    return ("local_cpu_reference_v1", platform.python_implementation(), platform.python_version(),
            executable, sys.version, platform.machine(), platform.libc_ver(), sys.float_info.rounds)


def admit_execution(source_manifest, source_commit):
    if (type(source_manifest) is not str or not re.fullmatch("[0-9a-f]{64}", source_manifest)
            or type(source_commit) is not str or not re.fullmatch("[0-9a-f]{40}", source_commit)):
        raise ValueError("Explicit published source identities are required")
    verify_source(HERE, source_manifest)
    verify_source(REFERENCE, REFERENCE_MANIFEST)
    result = Execution(source_manifest, source_commit, environment())
    _ISSUED[id(result)] = result
    return result


def checked(execution):
    if type(execution) is not Execution or _ISSUED.get(id(execution)) is not execution:
        raise ValueError("A source-admitted execution identity from this process is required")
    if execution.environment != environment():
        raise ValueError("The admitted process environment changed")
    verify_source(HERE, execution.source_manifest)
    verify_source(REFERENCE, REFERENCE_MANIFEST)
    return execution

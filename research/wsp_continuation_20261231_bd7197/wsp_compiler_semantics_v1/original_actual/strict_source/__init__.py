"""Narrow patched compiler and guarded original-splice entry points."""
from .mlp_backend import MLPAffine, MLPCompiler
from .python_mlp import compile_python_mlp
from .strict_contract import SpliceIsolationError, guarded_splice

__all__ = ["MLPAffine", "MLPCompiler", "compile_python_mlp",
           "SpliceIsolationError", "guarded_splice"]

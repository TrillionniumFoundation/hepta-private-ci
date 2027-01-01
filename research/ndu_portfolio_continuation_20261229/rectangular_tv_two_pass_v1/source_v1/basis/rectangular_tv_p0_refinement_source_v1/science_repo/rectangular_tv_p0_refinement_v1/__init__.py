"""Same-point complete-model re-evaluation; no outer optimizer."""
from .contract import VERSION, Result, Progress
from .evaluation import evaluate

__all__ = ["VERSION", "Result", "Progress", "evaluate"]

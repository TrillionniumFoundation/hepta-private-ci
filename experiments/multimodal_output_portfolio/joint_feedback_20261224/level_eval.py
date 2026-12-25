"""Frozen second-stage revaluation under exactly the same mixture tests."""
from mixture_eval import evaluate, Path, os

if __name__=="__main__":
    evaluate(Path(os.environ["GRID_ROOT"]),"level",extra=("level_eval.py","MIXTURE_LEVEL.md","mixture_level.py"))

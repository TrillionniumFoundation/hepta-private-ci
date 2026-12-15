"""Print a CPU job using the same global solver and four fresh synthetic groups."""
from pathlib import Path

root = Path(__file__).resolve().parent
print('import os\nfor var in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):\n    os.environ[var]="1"')
for src in [root.parent / "structure/model.py", root/"terminal.py", root/"trial.py",
            root/"consistent.py", root/"global_choice.py"]:
    for line in src.read_text().splitlines():
        if line.startswith('if __name__ == "__main__"'):
            break
        if not line.startswith(("from model import ", "from terminal import ", "from trial import ",
                                "from consistent import ")):
            print(line)
print('Path("result.json").write_text(json.dumps(run_global(seed=764430), allow_nan=False))')

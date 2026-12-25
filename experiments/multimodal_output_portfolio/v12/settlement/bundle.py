"""Print the exact self-contained CPU job for HeptaRuntime."""
from pathlib import Path

root = Path(__file__).resolve().parent
print('import os\nfor var in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):\n    os.environ[var]="1"')
for src in [root.parent / "structure/model.py", root / "terminal.py", root / "trial.py"]:
    for line in src.read_text().splitlines():
        if not line.startswith(("from model import ", "from terminal import ")):
            print(line)

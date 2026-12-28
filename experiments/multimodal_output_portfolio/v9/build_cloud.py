"""Print one self-contained scientific job for the v7/runtime/cloud.py router."""
from pathlib import Path
import sys

here = Path(__file__).resolve().parent


def build(name):
    def read(x):
        return (here / (x + ".py")).read_text()
    prefix = 'import os\nfor key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):\n    os.environ[key]="1"\n'
    body = read("law_control").split('if __name__')[0]
    if name == "robust":
        code = read("robust").split('if __name__')[0].replace(
            "from law_control import ACCURACY, Model, ETA, np, math, json", "")
        return prefix + body + "\n" + code + '\nwith open("result.json","w") as f:\n    json.dump(run_robust(), f, allow_nan=False, separators=(",",":"))\n'
    if name == "transfer":
        code = read("transfer").split('if __name__')[0].replace(
            "from law_control import Model, ETA, solve", "")
        return prefix + body + "\n" + code + '\nwith open("result.json","w") as f:\n    json.dump(experiment(), f, allow_nan=False, separators=(",",":"))\n'
    raise ValueError(name)


if __name__ == "__main__":
    sys.stdout.write(build(sys.argv[1]))

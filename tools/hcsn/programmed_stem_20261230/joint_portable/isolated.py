"""Exercise only the five runtime files in a clean working directory."""
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import numpy as np

D = Path(__file__).resolve().parent
FILES = ("05.b64", "10.b64", "SEEDS.json", "kernels.py", "restore.py")


def test():
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        for name in FILES:
            shutil.copyfile(D / name, Path(tmp) / name)
        child = subprocess.run([sys.executable, "-B", "restore.py"], cwd=tmp,
                               env={k:v for k,v in os.environ.items() if k != "PYTHONPATH"},
                               capture_output=True, text=True, check=True)
        audit = json.loads((D / "AUDIT.json").read_bytes())
        result = json.loads(child.stdout)
        for k, row in audit.items():
            for field in ("manifest", "counts", "tensors", "deterministic_checks", "unique_bytes", "target"):
                if result[k][field] != row[field]:
                    raise ValueError((k, field))
        if sorted(p.name for p in Path(tmp).iterdir()) != sorted(FILES):
            raise ValueError("unexpected file")
    return dict(python=platform.python_version(), numpy=np.__version__,
                files={n:(D/n).stat().st_size for n in FILES},
                total_bytes=sum((D/n).stat().st_size for n in FILES), result=result)


if __name__ == "__main__":
    print(json.dumps(test(), sort_keys=True, indent=2))

"""Replace this supervised process with the exact isolated scientific entry."""
import argparse
import os
from pathlib import Path
import sys

def main():
    parser = argparse.ArgumentParser()
    for name in ("entry", "freeze", "freeze-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    if any(not Path(value).is_absolute() for value in (args.entry, args.freeze, args.output)):
        raise ValueError("ABSOLUTE_SCIENTIFIC_PATHS")
    environment = {
        "PATH": str(Path(sys.executable).parent) + ":/usr/bin:/bin",
        "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1",
        "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
    }
    argv = [sys.executable, "-I", "-B", args.entry, "--source-freeze", args.freeze,
            "--freeze-sha256", args.freeze_sha256, "--output", args.output]
    os.execve(sys.executable, argv, environment)

if __name__ == "__main__":
    main()

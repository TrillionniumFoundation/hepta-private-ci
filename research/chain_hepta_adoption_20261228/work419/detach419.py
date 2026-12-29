"""Capture the checkpointed synthetic main file from a fresh controlled run."""
from pathlib import Path
import gzip
import json
import runpy
import sys
import tempfile

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    execute = runpy.run_path(str(HERE/"run419.py"))
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        root = Path(folder).resolve()
        result = execute["run"](root)
        clone = (root/"offline/history.db").read_bytes()
        execute["check"](execute["sha256"](clone).hexdigest() == result["detached_before_read"]["sha256"],
                         "extracted clone")
        with Path(sys.argv[1]).open("xb") as f:
            f.write(gzip.compress(clone, mtime=0))
    print(json.dumps(result, indent=2, sort_keys=True))

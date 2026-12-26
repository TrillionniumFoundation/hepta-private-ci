"""Package only the portable synthetic kernels, never the media features."""

import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def package():
    sources = {}
    for p in (
        "../../qvi_torch.py",
        "../policy_tree.py",
        "../generator.py",
        "../losses.py",
        "retained.py",
        "speed.py",
    ):
        path = HERE / p
        sources[path.name] = path.read_text()
    # generator.py imports only these two constants from the data frontend.
    sources["nine_data.py"] = (
        "import torch\nT = torch.float64\nWORDS = tuple(range(9))\n"
    )
    text = (
        """import tempfile,sys,runpy
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
    for name,text in """
        + json.dumps(sources)
        + """.items():
        (Path(d)/name).write_text(text,encoding="utf8")
    sys.path.insert(0,d)
    runpy.run_path(str(Path(d)/"speed.py"),run_name="__main__")
"""
    )
    return text.encode()


if __name__ == "__main__":
    opt = argparse.ArgumentParser()
    opt.add_argument("out", type=Path)
    target = opt.parse_args().out
    raw = package()
    compile(raw, "synthetic", "exec")
    with target.open("xb") as f:
        f.write(raw)
    print(hashlib.sha256(raw).hexdigest(), len(raw))

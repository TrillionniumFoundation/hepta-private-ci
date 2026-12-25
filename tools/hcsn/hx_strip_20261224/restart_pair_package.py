"""Pin the comparison to the same T4 trainer and training data as the first study."""

from pathlib import Path
import sys
from restart_char_package import build as base


def build():
    src = base()
    assert src.count("def eval_text(net, pair):") == 1
    pair = (Path(__file__).resolve().parent / "restart_pair.py").read_text()
    src = src.replace("def eval_text(net, pair):", pair + "\n\ndef eval_text(net, pair):")
    assert src.count("[11, 37, 83]") == 1
    src = src.replace("[11, 37, 83]", "[127, 239, 347]").replace(
        "char_device.json", "pair_device.json"
    )
    compile(src, "pair_job.py", "exec")
    return src


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build())

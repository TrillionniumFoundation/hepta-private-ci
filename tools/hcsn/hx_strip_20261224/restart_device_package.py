"""Generate one standalone NVRTC/CPU experiment using the shared recurrence."""

from pathlib import Path
import sys
from restart_package import build as reference


def build():
    setup = reference().split("def basis(x):", 1)[0]
    src = setup + Path(__file__).with_name("restart_device_trial.py").read_text()
    compile(src, "pool_job.py", "exec")
    return src


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build())

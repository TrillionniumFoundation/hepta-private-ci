"""Bundle the same GPU price and LIF kernels for context-length transfer."""

from pathlib import Path
import sys
from restart_char_package import build as base


def build():
    s = base().split("class LM(nn.Module):", 1)[0]
    s = s.replace('1 if kind == "zt"', '1 if kind == "ztshift"')
    s = s.replace('k in ("zshift", "tshift")', 'k in ("zshift", "ztshift", "tshift", "lifshift")')
    s = s.replace('== "lif"', '== "lifshift"')
    assert s.count('"lifshift"') == 3 and s.count('"ztshift"') == 2
    src = s + Path(__file__).with_name("restart_context.py").read_text()
    compile(src, "context_job.py", "exec")
    return src


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build())

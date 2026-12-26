"""Bundle the same public GRID measurements and the schedule and timing diagnostics without a network dependency."""
from pathlib import Path
import os
from av_data import digest, dump
from resource_opt import require
from verify_ewt import read


def build(root):
    info = read("pooled-feedback-source.json")
    source = root/"pooled_feedback_public.py"
    require(digest(source) == info["program"], "same numbers")
    prefix = source.read_text().split("\nif __name__ == ")[0]
    extension = Path("timing_value.py").read_text()
    extra = extension[extension.index("@torch.no_grad()"):]
    target = root/"timing_public.py"
    target.write_text(prefix+"\n\n"+extra)
    require(target.stat().st_size <= 256*1024, "profile")
    return dict(samples=info["samples"], array=info["array"], program=digest(target),
                length=target.stat().st_size, sources={k: digest(k) for k in ("timing_value.py",
                   "timing_prepare.py", "TIMING_VALUE.md", "pooled-feedback-source.json", "pooled_feedback.py",
                   "pooled-feedback-effects.json", "pooled.py")})


if __name__ == "__main__":
    os.umask(0o077)
    print(dump(Path("timing-source.json"), build(Path(os.environ["GRID_ROOT"]))))

"""Bundle the same public GRID measurements and the feedback treatments without a network dependency."""
from pathlib import Path
import os
from av_data import digest, dump
from resource_opt import require
from verify_ewt import read


def build(root):
    info = read("pooled-source.json")
    source = root/"pooled_public.py"
    require(digest(source) == info["program"], "same numbers")
    prefix = source.read_text().split("\nif __name__ == ")[0]
    extension = Path("pooled_feedback.py").read_text()
    extra = extension[extension.index("class Constrained("):]
    target = root/"pooled_feedback_public.py"
    target.write_text(prefix+"\n\n"+extra)
    require(target.stat().st_size <= 256*1024, "profile")
    return dict(samples=info["samples"], array=info["array"], program=digest(target),
                length=target.stat().st_size, sources={k: digest(k) for k in ("pooled_feedback.py",
                   "pooled_prepare.py", "pooled.py", "pooled-source.json", "pooled-effects.json", "POOLED_FEEDBACK.md")})


if __name__ == "__main__":
    os.umask(0o077)
    print(dump(Path("pooled-feedback-source.json"), build(Path(os.environ["GRID_ROOT"]))))

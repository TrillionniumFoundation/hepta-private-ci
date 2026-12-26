"""Record newly fitted models without running any score partition."""
from hashlib import sha256
from pathlib import Path
import sys

from interaction import EDITS, edit
from replay import HERE, PIN, check, sha, verified, write

FILES = ("PLAN.md", "interaction.py", "replay.py", "fit.py", "evaluate.py")


def digest(params):
    return [sha256(p.tobytes()).hexdigest() for p in params]


def sources():
    return {f: sha(HERE/f) for f in FILES}


def main(root):
    reference = verified(root)
    import numpy as np
    from compact import development, identity, score
    from optimizers import infer
    from prefix import DOMAINS
    lock = {"inputs": PIN, "sources": sources(), "numpy": np.__version__}
    for dom in DOMAINS:
        cols, data, dev = development(root/"taudata", dom)
        check(identity(dom, cols) == reference[dom]["manifest"], "projection")
        lock[dom] = {}
        for name in EDITS:
            params, info = edit(name, data)
            if name == "frozen":
                check(digest(params)[1] == reference[dom]["digest"]["full_bp_0_1"],
                      "random feature control")
            quality = score(dev, infer(dev.x, params))
            lock[dom][name] = {"info": info, "dev": quality, "digest": digest(params)}
            print(dom, name, info.get("distinct"), quality["old"], quality["new"], flush=True)
    write(root/"edits.json", lock)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())

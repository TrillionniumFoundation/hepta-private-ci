"""Read exact saved belief/head/state bytes in a genuinely separate process."""
import json
import os
from pathlib import Path
import sys

from ..numeric_belief_20261231.model import Belief
from .model import NDUHead, RUNTIME
from .qualify import digest, save


def main(directory):
    path = Path(directory)
    frozen = json.loads((path/"FROZEN.json").read_text())
    belief_raw, head_raw = (path/"belief.npz").read_bytes(), (path/"head.npz").read_bytes()
    if (digest(belief_raw) != frozen["belief_npz_sha256"] or digest(head_raw) != frozen["head_npz_sha256"]
            or RUNTIME != frozen["head_runtime"]):
        raise ValueError("cold artifact/runtime identity mismatch")
    belief = Belief.loads(belief_raw)
    head = NDUHead(head_raw, belief)
    state_raw = (path/"state.json").read_bytes()
    state = belief.restore(state_raw)
    result = dict(pid=os.getpid(), head_identity=head.identity, head_runtime=RUNTIME,
                  belief_id=belief.identity, state_sha256=digest(state_raw), decision=head.select(state))
    save(path/"COLD_RESULT.json", result)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main(sys.argv[1])

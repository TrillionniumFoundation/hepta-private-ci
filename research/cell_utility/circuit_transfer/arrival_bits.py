"""Export packed public correctness bits for independent local recomputation, not publication."""
from pathlib import Path
import json
import sys
import numpy as np
import sparse_replay as b


def bits(paths):
    data = b.dataset(*paths)
    z = b.ss.encode_inputs(data[5][472:])
    outcomes = {}
    packed = np.zeros(len(z),dtype="u1")
    for k in range(8):
        a,w = b.ss.weights(*b.model_at(data,k))
        result = b.ss.scores(z,a,w).argmax(axis=1)
        outcomes[str(k)] = result.tolist()
        packed |= (result==data[6]).astype("u1")<<k
    ref = json.loads((b.m.HOME/"sparse_score.json").read_bytes())
    b.check(b.m.digest(outcomes)==ref["actions"]==ref["prior"])
    return packed.tobytes().hex()


if __name__=="__main__":
    print(bits(list(map(Path,sys.argv[1:]))))

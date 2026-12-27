"""Bind the local class order and exclusion keys before test access."""
from pathlib import Path
from hashlib import sha256
import json
import os
import numpy as np
from .events import identity
from .fit import save

if __name__=="__main__":
    root = Path(os.environ["ARUN"])/"train"
    meta = json.loads((root/"fit.json").read_bytes())
    meta["label_identity"] = sha256((root/"classes.local").read_bytes()).hexdigest()
    with np.load(root/"models.local.npz",allow_pickle=False) as p:
        meta["seen"] = identity(p["seen"])
    save(root,"lock.json",meta)
    print(sha256((root/"lock.json").read_bytes()).hexdigest())

from pathlib import Path
from hashlib import sha256
import json
import numpy as np
base=Path(__file__).parent/"results"
inputs=list(base.glob("*.json"));assert len(inputs)==8
for f in inputs:
    r=json.loads(f.read_text());p=f.with_suffix(".npz")
    assert sha256(p.read_bytes()).hexdigest()==r["weights_sha256"]
    assert max(r["gain_direction_fd_errors"])<4e-10 and r["input_direction_fd_error"]<4e-11
    assert r["forward_error"]<1e-14
    assert r["train_ce_after"]<=r["train_ce_before"]+1e-13
    fisher=np.array(r["gauss_newton"])
    assert np.linalg.eigvalsh(fisher).min()>-1e-10
    with np.load(p) as a:
        assert (a["pre"]==a["truth"]).sum()==r["held_correct_before"]
        assert (a["post"]==a["truth"]).sum()==r["held_correct_after"]
        assert np.isfinite(a["w"]).all() and np.array_equal(a["gains"],r["new_gains"])
print("8 exact-gradient model/label records verified")

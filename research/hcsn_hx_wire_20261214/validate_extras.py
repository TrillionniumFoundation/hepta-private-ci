"""Trace auxiliary numbers to archived outputs. Run from this directory."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import numpy as np


def read(name):
    return json.loads(Path(name).read_text())


def exact_paired():
    blocks = read("paired.json")["blocks"]
    def bits(row):
        q = row["test"]
        return np.unpackbits(np.frombuffer(bytes.fromhex(q["correct"]),dtype=np.uint8))[:q["n"]].astype(int)
    differences = np.array([bits(b["inverse"])-bits(b["adam"]) for b in blocks]).sum(0)
    s,n = len(blocks),len(differences)
    counts = np.bincount(differences+s,minlength=2*s+1)
    dist = np.array([1.])
    for _ in range(n):
        dist = np.convolve(dist,counts/n)
    bounds = (np.searchsorted(np.cumsum(dist),[.025,.975])-s*n)/(n*s)
    return np.array([differences.mean()/s,*bounds])


def main():
    from har_summary import main as sensor_summary
    from sweep_summary import validate
    bundles = set()
    for row in Path("GPU_ZH.md").read_text().splitlines():
        if not row.startswith("| [pack_"): continue
        _,key,source,result,_ = [s.strip() for s in row.split("|")]
        name = key.split("(")[1].split(")")[0]
        out = "colab_"+name[5:-3].replace("cloud","result")+".json"
        bundles.add(name)
        if (sha256(subprocess.check_output([sys.executable,name])).hexdigest()!=source
                or sha256(Path(out).read_bytes()).hexdigest()!=result):
            raise ValueError("GPU artifact mismatch "+name)
    assert bundles=={"pack_"+k+".py" for k in ("cloud","compare","har","cuda","sweep","moments")}
    for tag in ("har","moments"):
        original = read(tag+"_summary.json")
        rebuilt = sensor_summary(tag)
        assert original.keys()==rebuilt.keys()
        for key,row in original.items():
            for stat,v in row.items():
                np.testing.assert_allclose(v,rebuilt[key][stat],atol=1e-8)
    validate(read("colab_sweep.json"),read("colab_compare.json"))
    for fn,amp in (("contact_train.json",.45),("contact_strong.json",.90)):
        c = read(fn)
        assert c["drive"]==amp and len(c["runs"])==40
        assert all(row["max_gradient_error"]<1e-8 for row in c["checks"].values())
        for row in c["runs"]:
            assert not row["changed"] and row["max_logit_error"]<1e-9
            assert (row["down"]>0)==(amp>.45)
    cr = read("contact_reach.json")
    assert min(r["x_lo"] for r in cr["weak"])/cr["denominator"]>.054
    assert cr["strong_receiver"][-1]["x_hi"]/cr["denominator"]<-.01
    for record in read("metric_gate.json").values():
        assert all(r["same_end"]==record["n"] for r in record["cases"] if r["sd"]==.1)
    memory = read("address.json")
    assert memory["bounds"]["drive_error"]<.12
    for j in (0,1):
        rows = [batch["rates"][j] for batch in memory["runs"]]
        assert sum(r["correct"] for r in rows)==49152
        assert sum(r["updated_correct"] for r in rows)==6144
        assert sum(r["retained_correct"] for r in rows)==43008
    idx = read("indexed.json")
    assert len(idx)==5 and all(max(r["checks"].values())<1e-7 for r in idx)
    assert len(read("wedge_train.json"))==30
    c = read("colab_compare.json")
    assert len(c["runs"])==18 and len(c["probe"])==15
    assert max(c["verify"].values())<2e-15
    c = read("colab_cuda.json")
    assert c["train"]["argmax_differences"]==0 and c["train"]["fused"]["hits"]==303
    assert all(max(t.values())< (1e-12 if name.endswith("64") else 1e-6)
               for name,t in c["verify"].items())
    for row in c["profile"]:
        q = np.median([a[0]/b[0] for a,b in zip(row["eager"],row["fused"])])
        np.testing.assert_allclose(q,row["median_paired_ratio"],rtol=2e-5)
    np.testing.assert_allclose(exact_paired()*100,[2.17,-.94,5.28],atol=.005)
    result = read("wedge.json")
    for row in result["cases"]:
        lo,hi = row["bridge"]
        pad = result["radius"]
        assert lo-pad<=row["active_probability"]<=hi+pad
        assert row["network_direction_error"]<2e-8
    print("GPU checksums, gradient comparisons, exact paired quantiles, bridge checks passed.")


if __name__=="__main__":
    main()

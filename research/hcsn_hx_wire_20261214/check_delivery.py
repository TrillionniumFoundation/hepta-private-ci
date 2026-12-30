"""Verify saved results locally. Optional rerun of scorers needs pinned AudioMNIST."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import gzip
import json
import subprocess
import sys

import numpy as np
import flow
from inference import load_checkpoint
from experiment import load_data, metrics
from manifest import verify
from summarize import aggregate


def read(name):
    return json.loads(Path(name).read_text())


def require(test, label):
    if not test:
        raise ValueError(label)


def main():
    args = ArgumentParser()
    args.add_argument("--audio")
    ns = args.parse_args()
    inv = verify(gzip.decompress(Path("inventory.tsv.gz").read_bytes()).decode())
    require(inv==read("inventory.json"), "tree metadata")
    content = read("content_scan.json")
    require(content["path_hash"]==inv["path_hash"] and content["per_root"]==inv["files_by_root"],
            "streaming content identity")
    require(content["stats"]["bytes"]==inv["sum_blob_sizes"], "byte count")
    r = read("runs.json")
    require(len(r)==100, "matched runs")
    saved = read("summary.json")
    for name in ("digits","audio"):
        new = aggregate(name,r)
        for model,row in saved[name].items():
            for key,val in row.items():
                if isinstance(val,dict):
                    for k,v in val.items():
                        np.testing.assert_allclose(new[model][key][k], v)
                else:
                    np.testing.assert_allclose(new[model][key],val)
    for line in Path("checkpoints/SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        require(sha256(Path(name).read_bytes()).hexdigest()==digest, name)
    for task in (("digits", "audio") if ns.audio else ("digits",)):
        x,y,groups = load_data(task,ns.audio)[2]
        with np.load(f"checkpoints/{task}_13_hx.npz",allow_pickle=False) as data:
            p = dict(data)
        pred = flow.run("hx",p,x)[0]
        exact = flow.run("hx",p,x,kernel=flow.exact)[0]
        np.testing.assert_allclose(pred,exact,rtol=0,atol=2e-10)
        score = metrics(pred,y,groups)
        require(score["correct"]==r[task+"_13_hx"]["test"]["correct"],"checkpoint "+task)
        direct = load_checkpoint(task,"direct")
        pred = flow.run("hx",direct,x)[0]
        target = read("active_edit.json")[task]["blocks"][0]["direct"]["test"]
        require(metrics(pred,y,groups)["correct"]==target["correct"],"direct "+task)
    colab = read("colab_result.json")
    require(colab["device"]=="cuda" and colab["test_hits"]==303,"T4 first run")
    require(max(colab["torch.float64"].values())<1e-12, "T4 double")
    require(max(colab["torch.float32"].values())<1e-5, "T4 single")
    require(sha256(Path("colab_result.json").read_bytes()).hexdigest()==
            "b0679e6147b921b5062f1c064e578475e67556fb7b4a07adc1f50194e8dcee53","T4 artifact")
    require(sha256(subprocess.check_output([sys.executable,"pack_cloud.py"])).hexdigest()==
            "92af2807142a7e78e975a72c1594d56aac6aeff079b7d5f38b531e793a4fc197","T4 source")
    for k,rep in read("lossless.json").items():
        for case in rep["cases"]:
            if case["fractional_bits"] in (None,16,24):
                require(case["changed"]==0,k)
    for run in read("stack.json")["results"]:
        for task in ("audio","digits"):
            require(run[task]["muted_acc"]<.12,"mute control")
    for f in (["rust_inference/direct_verify.py"],["validate_extras.py"],["hia/verify_native.py"],["-m","unittest","test_flow","test_baselines"]):
        subprocess.run([sys.executable,*f],check=True)
    print("Verified tree, grouped results, HIA returns, T4 replay artifact and available checkpoints.")


if __name__ == "__main__":
    main()

"""Collect five coupled interventions per prefix and their empirical sufficient statistics."""
from pathlib import Path
import hashlib
import json
import shutil
import sys

import numpy as np
import torch
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from history_only_controller_v1.forward import complete_history_path, file_sha, write_json
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation
from proper_joint_data_v1.frozen.joint_kernel_v4 import kernel
from run_intervention import configure_model, make_policy, seeds


def kernel_matrix(observations):
    """Use exactly the delivered text, PCM and quantized RGB resolution of the fixed joint kernel."""
    text = np.stack([v["text"] for v in observations])
    d = (text[:, None, :] != text[None, :, :]).sum(axis=2).astype(np.float64)
    for field, scale in (("audio", 32767), ("image", 255), ("video", 255)):
        v = np.stack([row[field].reshape(-1) for row in observations]).astype(np.float64)
        dot = v @ v.T
        diagonal = np.diag(dot)
        d += (diagonal[:,None]+diagonal[None,:]-2*dot)/(v.shape[1]*scale**2)
    return sum(np.exp(-d/(2*s*s)) for s in (.1,.3,1.))/3


def collect(study, retained, source):
    plan = json.loads((study/"PLAN.json").read_bytes())
    manifest = source/"HISTORY_CONTROLLER_SOURCE_MANIFEST.json"
    assert file_sha(manifest) == plan["history_manifest"]
    for name, pin in json.loads(manifest.read_bytes())["files"].items():
        assert file_sha(source/name) == pin
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    dest = study/"originals"
    dest.mkdir(exist_ok=False)
    assert shutil.disk_usage(study).free > 2**31
    model, _ = configure_model(retained, plan)
    initial = tensor_digest(model.state_dict())
    data = retained/"original-data/qualification"
    public_name = "public/"+plan["public"]+".npz"
    pins=json.loads((data/"ALL_FILES.json").read_bytes())["files"]
    assert file_sha(data/public_name) == pins[public_name]["sha256"]
    with np.load(data/public_name,allow_pickle=False) as f:
        public = {k:torch.from_numpy(f[k].copy())[None] for k in f.files}
    target, _ = read_observation(data/"templates/config-000/media")
    actions = plan["actions"]
    policies = []
    for a in actions:
        policy = make_policy(public,a)
        path = dest/f"POLICY-{a}.json"
        write_json(path,policy.payload())
        policies.append((a,policy,path))
    unique = set()
    for fold, count in plan["samples"].items():
        all_obs, bits = [], []
        for j in range(count):
            draws = seeds(plan,fold,j,0)
            for v in [draws["policy_seed"],*draws["core_seeds"],draws["emission_seed"]]:
                assert v not in unique
                unique.add(v)
            prefix = set()
            for a,policy,path in policies:
                where = dest/fold/f"prefix-{j:03d}"/a
                with torch.no_grad():
                    emitted, r = complete_history_path(model,public,policy,path,draws,where,
                                                       {"protocol":file_sha(study/"PLAN.json"),"action":a})
                assert [e[0] for e in r["history_word"]] == ["shared",a]
                assert r["service_account"]["spent_service_credits"] == (145 if a=="shared" else 130)
                obs, hashes = read_observation(where/"media")
                assert hashes == r["media_sha256"] and all(np.array_equal(obs[k],v) for k,v in emitted.items())
                all_obs.append(obs)
                prefix.add((r["history_word"][0][1],file_sha(where/"CORE-00.pt")))
            assert len(prefix)==1
            bits.append(next(iter(prefix))[0])
        K = kernel_matrix(all_obs+[target])
        sampled_error = max(abs(K[j,-1]-kernel(row,target)) for j,row in enumerate(all_obs))
        assert sampled_error < 1e-12 and np.array_equal(np.diag(K),np.ones(len(K)))
        assert np.min(K)>=0 and np.max(K)<=1
        n = len(all_obs)
        B = np.zeros((2*len(actions),n))
        counts = [bits.count(k) for k in (0,1)]
        assert all(counts)
        for i,b in enumerate(bits):
            for a in range(5):
                B[5*b+a,5*i+a]=1/count
        gram = B@K[:-1,:-1]@B.T
        # R(w)=w'gram w - 2m'w + 1, w comprises two simplex rows.
        target_mean = B@K[:-1,-1]
        bitp = np.array(counts)/count
        conditional_child = (B@(1/(1+K[:-1,-1]))).reshape(2,5)/bitp[:,None]
        np.save(dest/f"{fold}-JOINT_KERNEL.npy",K,allow_pickle=False)
        write_json(dest/f"{fold}-MODEL.json",{"actions":actions,"N":count,"bits":bits,"bit_prob":bitp.tolist(),
                   "gram":gram.tolist(),"target":target_mean.tolist(),"child":conditional_child.tolist(),
                   "minimum_gram_eigenvalue_descriptive":float(np.linalg.eigvalsh(gram).min()),
                   "matched_raw_target_kernels":n,"max_kernel_error_against_scalar":float(sampled_error)})
        print(fold,count,"prefixes retained",flush=True)
    assert initial == tensor_digest(model.state_dict())
    inventory = {p.relative_to(dest).as_posix():{"bytes":p.stat().st_size,"sha256":file_sha(p)}
                 for p in sorted(dest.rglob("*")) if p.is_file()}
    assert sum(k.endswith("/PATH.json") for k in inventory)==1120
    assert sum("/media/" in k for k in inventory)==4480
    write_json(dest/"ORIGINALS.json",inventory)
    write_json(dest/"COLLECTION.json",dict(paths=1120,core=2240,media=4480,original_payloads=len(inventory),
        raw_bytes=sum(r["bytes"] for r in inventory.values()),index_sha=file_sha(dest/"ORIGINALS.json"),
        seed_addresses=len(unique),models_fitted=0))

if __name__=="__main__":
    collect(*(Path(v) for v in sys.argv[1:]))

"""Exhaust the 156 stopped action words of a three-step Hepta process at each seed."""
import hashlib
import io
import itertools
import json
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path

import numpy as np
import torch
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from history_only_controller_v1.forward import complete_history_path, file_sha, write_json
from history_only_controller_v1.policy import FrozenHistoryPolicy,POLICY_DENOMINATOR,all_histories
from proper_joint_data_v1.frozen.joint_kernel_v4 import kernel
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation
from run_intervention import configure_model,seeds


def plan_word(public,word,study,histories):
    rows={}
    for h in histories:
        a=word[len(h.word)] if len(h.word)<len(word) else "stop"
        legal=h.legal_actions()
        assert a in legal
        rows[h.key]={k:str(POLICY_DENOMINATOR*int(k==a)) for k in legal}
    return FrozenHistoryPolicy(tensor_digest(public),rows,{"study":study,"open_loop":list(word)})


def keep_archive(root,dest):
    files=sorted(p for p in root.rglob("*") if p.is_file())
    mapping={p.relative_to(root).as_posix():(file_sha(p),p.stat().st_size) for p in files}
    temporary=dest.with_suffix(".partial")
    assert not temporary.exists() and not dest.exists()
    with tarfile.open(temporary,"w:gz",compresslevel=1) as tar:
        for p in files:
            name=p.relative_to(root).as_posix()
            m=tar.gettarinfo(str(p),arcname=name)
            m.mtime=m.uid=m.gid=0
            m.uname=m.gname=""
            with p.open("rb") as f:tar.addfile(m,f)
    seen=set()
    with tarfile.open(temporary,'r|gz') as tar:
        for m in tar:
            assert m.isfile() and m.name not in seen
            seen.add(m.name)
            assert (hashlib.file_digest(tar.extractfile(m),'sha256').hexdigest(),m.size)==mapping[m.name]
    assert seen==set(mapping)
    temporary.rename(dest)
    return dict(sha256=file_sha(dest),bytes=dest.stat().st_size,members=len(seen),raw_bytes=sum(x[1] for x in mapping.values()))


def collect(study,retained,src):
    plan=json.loads((study/"PLAN.json").read_bytes())
    source=src/"HISTORY_CONTROLLER_SOURCE_MANIFEST.json"
    assert file_sha(source)==plan["history_manifest"]
    for name,pin in json.loads(source.read_bytes())["files"].items():assert file_sha(src/name)==pin
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    model,_=configure_model(retained,plan)
    initial=tensor_digest(model.state_dict())
    data=retained/"original-data/qualification"
    name=plan["input"]
    raw=json.loads((data/"ALL_FILES.json").read_bytes())["files"]
    assert file_sha(data/name)==raw[name]["sha256"]
    with np.load(data/name,allow_pickle=False) as f:public={k:torch.from_numpy(f[k].copy())[None] for k in f.files}
    target,target_shas=read_observation(data/"templates/config-000/media")
    directory=study/"run"
    directory.mkdir(exist_ok=False)
    pd=directory/"policies"
    pd.mkdir()
    words=[w for length in range(4) for w in itertools.product(plan["actions"],repeat=length)]
    assert len(words)==156
    histories=all_histories()
    policies=[]
    for k,word in enumerate(words):
        policy=plan_word(public,word,plan["study"],histories)
        path=pd/f"{k:03d}.json"
        write_json(path,policy.payload())
        policies.append((policy,path))
    np.savez_compressed(directory/"target.npz",**target)
    write_json(directory/"words.json",words)
    all_stats=[]
    byte_total=sum(f.stat().st_size for f in pd.iterdir())
    for fold,count in plan["samples"].items():
        where=directory/fold
        where.mkdir()
        for j in range(count):
            assert shutil.disk_usage(study).free>24*2**30
            stream=seeds(plan,fold,j,0)
            prefix={}
            obs_rows={k:[] for k in target}
            records=[]
            target_file=where/f"seed-{j:02d}-originals.tar.gz"
            with tempfile.TemporaryDirectory(dir=where) as transient:
                d=Path(transient)
                for ix,(word,(policy,path)) in enumerate(zip(words,policies,strict=True)):
                    leaf=d/f"word-{ix:03d}"
                    with torch.no_grad():
                        _,r=complete_history_path(model,public,policy,path,stream,leaf,
                                                    {"study":plan["study"],"fold":fold,"scenario":j,"word_index":ix})
                    actual=r["history_word"]
                    assert [a for a,_ in actual]==list(word)
                    cost=r["service_account"]["spent_service_credits"]
                    assert cost==65+sum(40 if a=="shared" else 25 for a in word)<=190
                    for depth,transition in enumerate(r["core_transitions"],start=1):
                        key=tuple(word[:depth])
                        identity=(actual[depth-1][1],transition["after_state_sha256"],file_sha(leaf/f"CORE-{depth-1:02d}.pt"))
                        assert prefix.setdefault(key,identity)==identity
                    obs,shas=read_observation(leaf/"media")
                    assert shas==r["media_sha256"]
                    for k in obs:obs_rows[k].append(obs[k])
                    records.append(dict(word_index=ix,events=[b for _,b in actual],cost=cost,k_target=kernel(obs,target)))
                assert len(prefix)==155
                pin=keep_archive(d,target_file)
            npz=where/f"seed-{j:02d}-observations.npz"
            np.savez_compressed(npz,**{k:np.stack(v) for k,v in obs_rows.items()})
            receipt=where/f"seed-{j:02d}.json"
            write_json(receipt,{"scenario":j,"fold":fold,"stream":stream,"originals":pin,
                               "observations_sha256":file_sha(npz),"records":records})
            byte_total+=pin["bytes"]+npz.stat().st_size+receipt.stat().st_size
            assert byte_total<6*2**30
            all_stats.append([fold,j,file_sha(receipt),pin["members"],pin["raw_bytes"]])
            print(fold,j,pin["bytes"],pin["members"],flush=True)
    assert initial==tensor_digest(model.state_dict())
    write_json(directory/"COLLECTION.json",{"expected":plan["work"],"scenarios":all_stats,
               "retained_bytes_before_compact_indices":byte_total,"validated_common_prefix_packets":True,
               "study_plan":file_sha(study/"PLAN.json")})


if __name__=="__main__":
    collect(*(Path(v) for v in sys.argv[1:]))

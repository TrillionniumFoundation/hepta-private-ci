"""Validate a recovered full or partial scale report and optional public archives off-device."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import mean
import zipfile
import numpy as np


def raw_sha(stream):
    h=sha256()
    for block in iter(lambda:stream.read(1<<20),b""):h.update(block)
    return h.hexdigest()


def check(folder,check_archives):
    report=json.loads((folder/"result.json").read_text());cfg=report["configuration"]
    smoke=cfg["smoke"];stops=cfg["stops"];seeds=cfg["seeds"]
    if not smoke:
        assert seeds==[38071,38113,38287] and stops==[256,1024,3121,6242,12483,24966]
        assert set(cfg["arms"])=={"full","off","transformer","lif","lif_residual","hybrid"}
        assert report["device"]=="cuda" and "T4" in report["gpu_name"] and report["gpu_capability"]==[7,5]
    assert cfg["T"]==21 and cfg["B"]==32
    assert report["status"] in ("COMPLETED","PARTIAL_REQUIRES_RESUME","RUNNING","ERROR")
    n=report["partitions"]["train"]["windows"];ids={}
    for seed in seeds:
        idx=np.random.default_rng(seed).integers(0,n,size=(max(stops),32),dtype=np.int64)
        ids[seed]={s:sha256(idx[:s].astype("<i8",copy=False).tobytes()).hexdigest() for s in stops}
    findings={};frozen={}
    for key,run in report["arms"].items():
        arm=run["arm"];seed=run["seed"];assert key==f"{arm}-{seed}"
        completed=[]
        for step in stops:
            p=run["points"].get(str(step))
            if p is None:continue
            assert p["targets"]==step*672 and p["step"]==step and p["index_sha256"]==ids[seed][step]
            assert p["bp_steps"]==step-(stops[0] if arm=="hybrid" else 0)
            assert bool(p["optimizer_moment_tensors"])==bool(p["bp_steps"])
            if p["bp_steps"]:
                assert p["optimizer_moment_device"]==report["device"]
                assert any(p["changed_from_initialized_fp32_by_tensor"].values())
            for split in ("validation","test"):
                m=p[split];per=m["per_window_bpb"]
                assert len(per)==m["windows"]==report["panels_scored"] and m["targets"]==21*len(per)
                assert abs(mean(per)-m["bpb"])<1e-12
                assert sha256(np.asarray(per,dtype="<f8").tobytes()).hexdigest()==m["array_sha256"]
            if arm.startswith("lif"):
                values=p["validation"]["binary_activity"];assert len(values)==4
                for blk in values:
                    assert 0<=blk["rate"]<=1 and blk["silent"]+blk["always"]+blk["varying"]==blk["units"]==896
            completed.append(step)
        assert completed==stops[:len(completed)]
        if run["completed"]:
            assert completed==stops
            final=run["points"][str(stops[-1])]
            assert final["whole_test"]["targets"]==(32*21 if smoke else report["partitions"]["test"]["scorable_target_bytes"])
            assert max(final["structure"]["prefix_maximum_errors"])<=3e-5
            if arm in ("full","off","hybrid"):assert final["structure"]["wall_input_displacement_after_each_boundary_clamp"]==[0.]*4
            assert run["deploy"]["cold_whole_test"]["targets"]==final["whole_test"]["targets"]
            frozen[run["deploy"]["file"]]=run["deploy"]["sha256"]
        findings[key]={"step":run["step"],"rungs":completed,"complete":run["completed"]}
    if report["status"]=="COMPLETED":assert len(frozen)==len(seeds)*len(cfg["arms"])
    if report["status"] in ("COMPLETED","PARTIAL_REQUIRES_RESUME"):assert set(report["completed_arm_seeds"])=={key for key,val in findings.items() if val["complete"]}
    for seed,table in report["statistical_reference"].items():
        for s,v in table.items():assert v["training_targets"]==int(s)*672 and v["trained_index_sha256"]==ids[int(seed)][int(s)]
    archived={}
    if check_archives:
        for name in ("weights.zip","resume.zip"):
            with (folder/name).open("rb") as source:actual=raw_sha(source)
            assert actual==report["weights_zip_sha256" if name=="weights.zip" else "resume_zip_sha256"]
            archived[name]=actual
        with zipfile.ZipFile(folder/"weights.zip") as z:
            assert set(frozen)==set(z.namelist())
            for k,v in frozen.items():
                with z.open(k) as f:assert raw_sha(f)==v
        with zipfile.ZipFile(folder/"resume.zip") as z:
            m=json.loads(z.read("manifest.json"));assert m["states"]==report["durable_state_files"]
            assert m["configuration_sha256"]==report["configuration_sha256"] and m["weights_zip_sha256"]==archived["weights.zip"]
            assert set(z.namelist())=={"manifest.json",*m["states"]}
            for k,v in m["states"].items():
                with z.open(k) as f:assert raw_sha(f)==v
    return {"status":report["status"],"smoke":smoke,"configuration_sha256":report["configuration_sha256"],
            "arms":findings,"archives_checked":archived}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("folder",type=Path);p.add_argument("--archives",action="store_true")
    a=p.parse_args();print(json.dumps(check(a.folder,a.archives),indent=2))

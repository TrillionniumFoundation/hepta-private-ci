"""Verify curator seconds, the sealed slow-drive model, and the original RK4 crossings."""
import argparse
import ctypes
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
import numpy as np


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(root):
    drive=root/"allen_drive"
    def js(p):return json.loads(p.read_text())
    manifest=js(drive/"external-sources.json")
    seal=js(drive/"seal.json")
    exact=js(drive/"exact-spikes.json")
    ref=js(drive/"rk4-results.json")["full"]["256"]
    stored=js(drive/"working/times-rk4-full.json")
    conv=js(drive/"convergence-results.json")
    assert exact["parent"]==sha(drive/"external-sources.json")
    assert manifest["sealed_sha256"]==conv["seal"]==sha(drive/"seal.json")
    assert conv["true_spike_sha256"]==sha(drive/"exact-spikes.json")
    for f,h in seal["training_sources"].items(): assert sha(drive/f)==h,(f,h)
    eproot=root/"allen_endpoint"
    assert manifest["parent_manifest_sha256"]==sha(eproot/"additional_sources.json")
    previous={(str(r["donor"]),s["sweep"]) for r in js(root/"allen_external/sources.json")["records"] for s in r["sweeps"]}
    trials=[]; griderr=0.; minisi=float("inf")
    for record in manifest["records"]:
        donor=str(record["donor"]); specimen=record["specimen"]
        curr=drive/"working/external"/f"{donor}-{specimen}.npz"
        assert sha(curr)==record["data_sha256"]
        assert exact["people"][donor]["nwb_sha256"]==record["nwb_sha256"]
        with np.load(curr) as d:
            for j,sw in enumerate(record["sweeps"]):
                sweep=sw["sweep"]; fs=int(sw["sample_rate"]); assert (donor,sweep) not in previous
                n=int(sw["bins"]); observed=np.array(exact["people"][donor]["events"][str(sweep)])
                ij=np.floor(observed/.005+1e-10).astype(int)
                assert np.array_equal(np.bincount(ij,minlength=n),d[f"n{j}"])
                times=observed[observed>=.05]; grid=np.rint(times*fs).astype(np.int64)
                assert len(times)==len(observed)
                if len(times):griderr=max(griderr,float(np.max(np.abs(times*fs-grid))))
                if len(times)>1:minisi=min(minisi,float(np.diff(times).min()))
                pred=np.array(stored[f"{donor}/{sweep}"])
                trials.append({"donor":donor,"sweep":sweep,"stimulus":sw["stimulus"],"n":n,"fs":fs,
                               "grid":grid,"true":times,"pred":pred,"input":d[f"i{j}"].astype(float)/100})
    assert len(trials)==manifest["disjoint_sweeps"]==110
    assert griderr<1e-7 and len(stored)==len(trials)
    meta={"source_sha256":sha(Path(__file__)),"donors":len(set(t["donor"] for t in trials)),
          "trials":len(trials),"raw_event_count":sum(len(t["true"]) for t in trials),
          "prediction_count":sum(len(t["pred"]) for t in trials),"max_sample_grid_error":griderr,
          "minimum_observed_isi_seconds":minisi,"input_hashes":{str(p.relative_to(root)):sha(p) for p in
                [drive/n for n in ("seal.json","external-sources.json","exact-spikes.json","exact_spikes.py",
                 "crossing.cpp","convergence.py","rk4-results.json","working/times-rk4-full.json")]},
          "nwb_sources":[{"donor":r["donor"],"specimen":r["specimen"],"nwb_file_id":r["nwb_file_id"],
                          "nwb_sha256":r["nwb_sha256"],"nwb_bytes":r["nwb_bytes"]}
                         for r in manifest["records"]],"stored_reference":ref["true_continuous"],
          "stored_shift_reference":ref["shift_100ms"],"full_parameters":seal["arms"]["full"]["params"]}
    return trials,meta


def replay(root,trials,meta):
    drive=root/"allen_drive"
    with tempfile.TemporaryDirectory() as folder:
        lib=Path(folder)/"crossings.so"
        subprocess.run(["c++","-O3","-std=c++17","-fPIC","-shared",str(drive/"crossing.cpp"),"-o",str(lib)],check=True)
        fn=ctypes.CDLL(str(lib)).trace_crossings_order
        i=ctypes.c_int; arr=np.ctypeslib.ndpointer(np.float64,1,flags="C_CONTIGUOUS")
        fn.argtypes=[i,i,i,i,arr,i,arr,arr,ctypes.c_double,arr,arr,arr,i,arr];fn.restype=i
        with np.load(root/"allen_voltage/prices.npz") as z: e,s,g=z["equity"],z["slope"],float(z["gamma"])
        params=np.array(meta["full_parameters"]);mx=0.
        for t in trials:
            n=t["n"];v=np.empty(n);u=np.empty(n);times=np.empty(2*n+100)
            count=fn(4,0,256,n,t["input"],len(e),e,s,g,params,v,u,len(times),times)
            assert count>=0
            pred=times[:count][times[:count]>=.05]
            assert len(pred)==len(t["pred"])
            if len(pred):mx=max(mx,np.max(abs(pred-t["pred"])))
        assert mx<1e-8
        meta["rerun_max_crossing_difference_seconds"]=float(mx)
        meta["rk4_substeps_per_5ms"]=256


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("root",type=Path)
    ap.add_argument("--output",type=Path,default=Path("source_validation.json"))
    ap.add_argument("--panel",type=Path,default=Path("trial_panel.json"))
    a=ap.parse_args();tr,details=load(a.root.resolve());replay(a.root.resolve(),tr,details)
    records=[{"donor":t["donor"],"sweep":t["sweep"],"stimulus":t["stimulus"],"n":t["n"],
              "fs":t["fs"],"grid":t["grid"].tolist(),"true":t["true"].tolist(),
              "pred":t["pred"].tolist()} for t in tr]
    panel={"curator_attribution":"Allen Institute for Brain Science. Allen Cell Types Database.",
           "data_terms":"https://alleninstitute.org/legal/terms-of-use",
           "source":"https://celltypes.brain-map.org","trials":records}
    a.panel.write_text(json.dumps(panel,separators=(",",":"),allow_nan=False)+"\n")
    details["trial_panel_sha256"]=sha(a.panel)
    a.output.write_text(json.dumps(details,indent=2)+"\n")
    print(len(tr),details["rerun_max_crossing_difference_seconds"])

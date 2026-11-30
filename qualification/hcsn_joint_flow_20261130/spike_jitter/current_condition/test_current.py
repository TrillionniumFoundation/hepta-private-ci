"""Offline secondary test conditional on the recorded drive within each coarse bin."""
import argparse
import base64
import ctypes
import gzip
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from verify_sources import sha
from jitter_test import greedy,summarize,TOL,REPS,SEED


def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,default=HERE/"result.json")
    args=ap.parse_args()
    panel=HERE.parent/"trial_panel.json";tagfile=HERE/"current_tags.json.gz"
    trials=json.loads(panel.read_text())["trials"];tags=json.loads(gzip.decompress(tagfile.read_bytes()))
    assert tags["parent_panel_sha"]==sha(panel)==json.loads((HERE.parent/"source_validation.json").read_text())["trial_panel_sha256"]
    donors=sorted(set(t["donor"] for t in trials))
    sims=np.zeros((REPS,len(donors),len(TOL)),np.int32)
    observed=np.zeros((len(donors),len(TOL)),np.int32);denom=np.zeros(len(donors))
    total_mixed=0;total_windows=0; varying_events=0;all_events=0
    src=HERE/"current_jitter.cpp";attempts=0
    with tempfile.TemporaryDirectory() as tmp:
        so=Path(tmp)/"conditional.so";subprocess.run(["c++","-O3","-std=c++17","-shared","-fPIC",str(src),"-o",str(so)],check=True)
        fn=ctypes.CDLL(str(so)).simulate
        i=ctypes.c_int;r=np.ctypeslib.ndpointer(np.float64,1,flags="C_CONTIGUOUS")
        u=np.ctypeslib.ndpointer(np.int64,1,flags="C_CONTIGUOUS");b=np.ctypeslib.ndpointer(np.uint8,1,flags="C_CONTIGUOUS")
        y=np.ctypeslib.ndpointer(np.int32,2,flags="C_CONTIGUOUS")
        fn.argtypes=[i,ctypes.c_uint64,i,u,i,r,i,i,b,i,r,y];fn.restype=ctypes.c_longlong
        for idx,(t,z) in enumerate(zip(trials,tags["rows"],strict=True)):
            assert (t["donor"],t["sweep"],t["n"])==(z["donor"],z["sweep"],z["n"])
            flag=np.unpackbits(np.frombuffer(base64.b64decode(z["bits_b64"]),dtype=np.uint8))[:t["n"]]
            obs=np.asarray(t["grid"],np.int64);p=np.asarray(t["pred"],float);d=donors.index(t["donor"])
            true=np.asarray(t["true"],float)
            observed[d]+=[greedy(p,true,tol) for tol in TOL]
            denom[d]+=len(p)+len(obs);all_events+=len(obs)
            fs=t["fs"]; ticks=obs//(fs//200)
            for s in range(10,len(flag),40):
                active=int(((ticks>=s)&(ticks<s+40)).sum())
                if active:
                    total_windows+=1
                    if flag[s:s+40].min()<flag[s:s+40].max():
                        total_mixed+=1;varying_events+=active
            out=np.empty((REPS,len(TOL)),np.int32)
            seed=int(np.random.SeedSequence([SEED,202,idx]).generate_state(1,dtype=np.uint64)[0])
            made=fn(REPS,seed,len(obs),obs,len(p),p,fs,t["n"],flag,len(TOL),TOL,out)
            assert made>=REPS
            attempts+=made;sims[:,d,:]+=out
    result={"source_sha":sha(Path(__file__)),"kernel_sha":sha(src),"input_tags_sha":sha(tagfile),
            "generation_sha":sha(HERE/"prepare_tags.py"),"panel_sha":sha(panel),
            "replicates":REPS,"sweep_proposals":attempts,"active_windows":total_windows,
            "mixed_current_active_windows":total_mixed,"events_in_mixed_windows":varying_events,"all_events":all_events,
            "stats":summarize(observed,sims,donors,denom)}
    args.output.write_text(json.dumps(result,indent=2)+"\n")
    print({k:[round(v["jitter_mean_matches"],2),v["upper_p_donor_equal"],v["upper_p_maxT_5_tolerances"]] for k,v in result["stats"].items()})
if __name__=="__main__":main()

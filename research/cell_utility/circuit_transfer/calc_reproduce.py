"""Reproduce the public arithmetic suite in fresh temporary directories, without a provider."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import os
import subprocess
import sys

import calc_program as p


def invoke(exe,base,name,*args):
    expected = (base/(name+".json")).read_bytes()
    env = dict(os.environ,OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1")
    print("Running "+name,file=sys.stderr,flush=True)
    raw = subprocess.check_output([str(exe),"-B",str(base/(name+".py")),*map(str,args)],cwd=base,env=env)
    result = dict(file=name,archived_sha256=sha256(expected).hexdigest())
    if name=="calc_edit":
        # Clock-derived pass flags and numerical roundoff are not portable artifacts.
        def core(d):
            return {k:d[k] for k in ("scores","sealed","oracle","panels","production")}
        actual,original = json.loads(raw),json.loads(expected)
        p.check(core(actual)==core(original) and actual["max_weight_gap"]<1e-9,"readout replay")
        result.update(fresh_timings_ns=actual["timing_ns"],fresh_summary=actual["summary"],
                      digest_scope="selection and counts",fresh_version=actual["numpy"])
    else:
        p.check(raw==expected,"changed "+name)
        result.update(digest_scope="all bytes")
    return result


def run(gsm,svamp,cog,chain,sdk):
    src = p.HERE
    here = Path(sys.executable)
    p.data(gsm)
    sources = sha256((src/"calc_sources.json").read_bytes()).hexdigest()
    verified = []
    with TemporaryDirectory(prefix="public-arithmetic-") as tmp:
        root = Path(tmp)
        formal,hand,transfer,external = [root/k for k in ("arithmetic","handoff","transfer","outcome")]
        verified.append(invoke(here,src,"calc_stream",gsm,formal))
        # Isolate the training-time comparison from all concurrent replays in this script.
        verified.append(invoke(here,src,"calc_edit",gsm,formal))
        tasks = [
            (sdk,src,"calc_sdk",gsm,formal),
            (here,src,"calc_transfer",gsm,svamp,transfer),
            (here,src,"calc_wire",gsm,formal),
            (here,src,"calc_handoff",gsm,hand),
            (here,src,"calc_match",gsm,formal),
            (here,src,"calc_actions",svamp),
            (here,src,"calc_replicate",gsm,svamp,cog,external),
        ]
        with ThreadPoolExecutor(max_workers=4) as pool:
            verified.extend(pool.map(lambda t:invoke(*t),tasks))
        for name,args in [
            ("calc_outcome",(gsm,formal,src)),
            ("calc_credit",(gsm,formal,src)),
            ("calc_external",(gsm,src,svamp,transfer)),
            ("calc_settle",(svamp,src)),
            ("calc_pool",(gsm,svamp,cog,src,external)),
        ]:
            verified.append(invoke(here,chain,name,*args))
    p.check(len({z["file"] for z in verified})==14)
    return dict(sources_sha256=sources,files=verified,verified=14,production=False,external_model=False)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ("gsm","svamp","cog","chain","sdk"):
        parser.add_argument("--"+k,type=Path,required=True)
    args = parser.parse_args()
    # Preserve an interpreter's venv path, including a final symlink.
    print(p.canonical(run(*(v.absolute() for v in (args.gsm,args.svamp,args.cog,args.chain,args.sdk)))))

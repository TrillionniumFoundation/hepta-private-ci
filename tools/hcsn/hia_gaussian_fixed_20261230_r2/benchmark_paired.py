"""Paired scalar timings of qualified fixed-point and software-binary64 HIA."""
import argparse
from datetime import datetime,timezone
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import statistics
import time
import uuid
import numpy as np
import scipy
from scipy.special import ndtr

HERE=Path(__file__).resolve().parent


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result)
    return result


def run(old_directory,new_directory):
    old_service=module("gaussian_latency_old",HERE.parent/"hia_gaussian_20261230_r2/service.py")
    new_service=module("gaussian_latency_fixed",HERE/"service.py")
    old,new=old_service.ServiceGaussian(old_directory),new_service.ServiceGaussian(new_directory)
    x=np.linspace(-7.9,7.9,2048).tolist()
    raw=[new_service.bits(t) for t in x]
    norm=1/math.sqrt(2*math.pi)
    methods={
      "old_cdf_public":(old.evaluate,x),
      "old_cdf_u64_abi":(old.functions[0],raw),
      "new_cdf_public":(new.evaluate,x),
      "new_cdf_u64_abi":(new.functions[0],raw),
      "scipy_cdf_scalar":(lambda t:float(ndtr(t)),x),
      "old_derivative_public":(lambda t:old.evaluate(t,True),x),
      "old_derivative_u64_abi":(old.functions[1],raw),
      "new_derivative_public":(lambda t:new.evaluate(t,True),x),
      "new_derivative_u64_abi":(new.functions[1],raw),
      "numpy_density_scalar":(lambda t:float(np.exp(-.5*t*t)*norm),x)}
    times={name:[] for name in methods};outputs={}
    for function,inputs in methods.values():
        [function(t) for t in inputs[:256]]
    names=list(methods)
    for repetition in range(9):
        shift=repetition%len(names)
        for name in names[shift:]+names[:shift]:
            function,inputs=methods[name]
            start=time.perf_counter_ns()
            values=[function(t) for t in inputs]
            elapsed=time.perf_counter_ns()-start
            times[name].append(elapsed);outputs[name]=values
    cases={}
    for name,rows in times.items():
        median=statistics.median(rows)
        cases[name]=dict(samples=len(x),repetitions=9,raw_batch_ns=rows,
            median_ns_per_scalar=median/len(x),minimum_ns_per_scalar=min(rows)/len(x),
            maximum_ns_per_scalar=max(rows)/len(x),
            median_absolute_deviation_batch_ns=statistics.median(abs(t-median) for t in rows))
    def latency(name):
        return cases[name]["median_ns_per_scalar"]
    ratios={}
    for kind,base in (("cdf","scipy_cdf_scalar"),("derivative","numpy_density_scalar")):
        ratios[kind]=dict(old_over_new_public=latency("old_"+kind+"_public")/latency("new_"+kind+"_public"),
            old_over_new_u64_abi=latency("old_"+kind+"_u64_abi")/latency("new_"+kind+"_u64_abi"),
            new_over_library_public=latency("new_"+kind+"_public")/latency(base),
            old_over_library_public=latency("old_"+kind+"_public")/latency(base))
    differences={}
    for kind,base in (("cdf","scipy_cdf_scalar"),("derivative","numpy_density_scalar")):
        for version in ("old","new"):
            differences[version+"_"+kind]=float(np.max(abs(
                np.asarray(outputs[version+"_"+kind+"_public"])-outputs[base])))
    return dict(schema="hepta.hcsn.gaussian-paired-scalar-latency.v1",
        execution_id=str(uuid.uuid4()),observed_at_utc=datetime.now(timezone.utc).isoformat(),
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        source_service_sha256={"old":hashlib.sha256((HERE.parent/"hia_gaussian_20261230_r2/service.py").read_bytes()).hexdigest(),
                              "new":hashlib.sha256((HERE/"service.py").read_bytes()).hexdigest()},
        old_build=old.manifest,new_build=new.manifest,cases=cases,ratios=ratios,
        value_max_abs_difference=differences,
        versions=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
                      system=platform.system(),machine=platform.machine()),
        scope="Same process/host, 256 warmup calls, 2048 fixed inputs, nine rotated-order repetitions. Each row includes Python list traversal. Public wrappers include guards, counters, bit transport and ctypes; ABI rows take prepacked u64. Shared host variation and order imbalance remain. No vectorized, accelerator, whole-network or population-speed guarantee.")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--old-directory",type=Path,required=True)
    parser.add_argument("--new-directory",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    result=run(args.old_directory,args.new_directory)
    with args.output.open("x") as f:f.write(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,separators=(",",":")))

"""Exploratory scalar latency on the qualified HIA artifacts."""
import argparse
from datetime import datetime, timezone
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
spec=importlib.util.spec_from_file_location("gaussian_latency_service",HERE/"service.py")
service=importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)


def run(directory):
    native=service.ServiceGaussian(directory)
    x=np.linspace(-7.9,7.9,2048).tolist()
    raw=[service.bits(t) for t in x]
    norm=1/math.sqrt(2*math.pi)
    methods={
        "hia_cdf_public":(native.evaluate,x),
        "hia_cdf_u64_abi":(native.functions[0],raw),
        "scipy_cdf_scalar":(lambda t:float(ndtr(t)),x),
        "hia_derivative_public":(lambda t:native.evaluate(t,True),x),
        "hia_derivative_u64_abi":(native.functions[1],raw),
        "numpy_density_scalar":(lambda t:float(np.exp(-.5*t*t)*norm),x)}
    times={name:[] for name in methods}
    outputs={}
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
            times[name].append(elapsed)
            outputs[name]=values
    cases={}
    for name,rows in times.items():
        median=statistics.median(rows)
        cases[name]=dict(samples=len(x),repetitions=9,raw_batch_ns=rows,
            median_ns_per_scalar=median/len(x),minimum_ns_per_scalar=min(rows)/len(x),
            maximum_ns_per_scalar=max(rows)/len(x),
            median_absolute_deviation_batch_ns=statistics.median(abs(t-median) for t in rows))
    return dict(schema="hepta.hcsn.gaussian-scalar-latency.v1",execution_id=str(uuid.uuid4()),
        observed_at_utc=datetime.now(timezone.utc).isoformat(),
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        service_source_sha256=hashlib.sha256((HERE/"service.py").read_bytes()).hexdigest(),
        modules=native.manifest["modules"],cases=cases,
        value_max_abs_difference={
          "cdf":float(np.max(abs(np.asarray(outputs["hia_cdf_public"])-outputs["scipy_cdf_scalar"]))),
          "density":float(np.max(abs(np.asarray(outputs["hia_derivative_public"])-outputs["numpy_density_scalar"])))},
        ratios={"cdf":cases["hia_cdf_public"]["median_ns_per_scalar"]/cases["scipy_cdf_scalar"]["median_ns_per_scalar"],
                "density":cases["hia_derivative_public"]["median_ns_per_scalar"]/cases["numpy_density_scalar"]["median_ns_per_scalar"]},
        versions=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
                      system=platform.system(),machine=platform.machine()),
        scope="One-process rotated-order scalar timings on a shared host, all rows include identical Python list traversal. Public wrappers include guards/counters/bit transport/ctypes; ABI rows omit bit transport. No vectorized baseline, population speed guarantee, accelerator result or whole-network claim.")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--build-directory",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    result=run(args.build_directory)
    with args.output.open("x") as f:f.write(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,separators=(",",":")))

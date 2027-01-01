"""Fit-only process: reads a shared matrix packet, never a world/model/oracle."""
import json
from pathlib import Path
import sys
import time
from common import read, write_new, write_json, require, identity, numeric_profile, duration, wire
from gram import load_gram
from solve import exact_spd_certificate, direct, adam, solution_certificate

def main():
    require(len(sys.argv) == 3, "FIT_INPUT_AND_OUTPUT_ARGUMENTS")
    request_path, out = Path(sys.argv[1]), Path(sys.argv[2])
    request_raw = read(request_path)
    req = json.loads(request_raw)
    require(req["schema"] == "hepta.learned-lsq159.fit-request.v1"
            and req["arm"] in ("spectral_lsq159","adam_lsq159"), "FIT_REQUEST")
    out.mkdir(exist_ok=False)
    require(req["output_bytes"] == 32 << 20, "FIXED_FIT_OUTPUT_BUDGET")
    used = 0
    def put(name, data, final=False):
        nonlocal used
        limit = req["output_bytes"] if final else req["output_bytes"]-(1<<20)
        require(used+len(data) <= limit, "FIT_OUTPUT_BYTES")
        pin = write_new(out/name,data)
        used += len(data)
        return pin
    started = time.monotonic(),time.process_time()
    result = {"completed": False, "input_request": identity(request_raw),
              "model_forward_calls": 0, "model_backward_calls": 0,
              "teacher_queries": 0, "policy_PMFs": 0}
    try:
        import numpy as np
        profile = numeric_profile(np)
        require(profile == req["numeric_profile"], "FIT_NUMERIC_PROFILE")
        G,b,c,manifest,gram_raw = load_gram(np,req["gram_directory"],req["gram_manifest"])
        require(manifest["binding"]["fit_constraints"] == req["constraints"],
                "SAME_CONSTRAINT_PACKET")
        constraints = req["constraints"]
        before_certificate = time.monotonic(),time.process_time()
        spd = exact_spd_certificate(np,G,constraints["matrix_lower_bound"])
        spd_pin = put("SPD_CERTIFICATE.json",wire(spd))
        spd_time = duration(before_certificate)
        before_fit = time.monotonic(),time.process_time()
        if req["arm"] == "spectral_lsq159":
            d,lam,counts = direct(np,G,b,constraints["radius"],constraints["reservation"])
        else:
            d,lam,history,counts = adam(np,G,b,constraints["radius"],constraints["reservation"])
            put("ADAM_HISTORY.f64le",history.tobytes(order="C"))
        fit_time = duration(before_fit)
        before_final = time.monotonic(),time.process_time()
        certificate = solution_certificate(np,G,b,c,d,constraints["radius"],
                                           constraints["matrix_lower_bound"],lam)
        cert_time = duration(before_final)
        parameter_pin = put("parameters.f64le",d.tobytes(order="C"))
        require(read(request_path) == request_raw, "FIT_REQUEST_UNCHANGED")
        load_gram(np,req["gram_directory"],req["gram_manifest"])
        result.update(completed=True, arm=req["arm"], parameter=parameter_pin,
            gram=req["gram_manifest"], numeric_profile=profile,
            SPD_certificate=spd_pin, certificate=certificate, counts=counts,
            shared_matrix_validation_time=spd_time, optimization_time=fit_time,
            final_certificate_time=cert_time, total_time=duration(started),
            scientific_scope="sealed compiled quadratic; no new end-to-end evaluation",
            input_files_unchanged=True)
    except BaseException as exc:
        import traceback
        result["error"]={"type":type(exc).__name__,"message":str(exc),
                         "traceback":traceback.format_exc()}
        result["total_time"]=duration(started)
    result["output_bytes_before_result"] = used
    put("RESULT.json",wire(result),final=True)
    return 0 if result["completed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())

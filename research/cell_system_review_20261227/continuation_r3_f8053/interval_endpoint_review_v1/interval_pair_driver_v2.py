"""Independent interval validation of the twelve frozen native update pairs."""
import os,sys,json,gzip,hashlib,time,platform,types,traceback
from pathlib import Path
from decimal import Decimal
def digest(raw):
    return hashlib.sha256(raw).hexdigest()
def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def run():
    started=time.perf_counter_ns()
    if digest(INTERVAL_SOURCE.encode())!=INTERVAL_SOURCE_SHA:
        raise ValueError("interval evaluator identity changed")
    module=types.ModuleType("frozen_interval_forward")
    exec(compile(INTERVAL_SOURCE,"frozen_interval_forward.py","exec"),module.__dict__)
    root=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    loaded=[]
    for spec in FROZEN_REQUESTS:
        raw=gzip.decompress((root/(spec["name"]+".gz")).read_bytes())
        if len(raw)!=spec["bytes"] or digest(raw)!=spec["sha256"]:
            raise ValueError("frozen request bytes changed: "+spec["name"])
        value=json.loads(raw)
        if value["schema"]!="hepta.native-update.interval-request.v1" or value["q_fraction_bits"]!=40:
            raise ValueError("unexpected request semantics")
        if value["source_commit"]!="a09f6a410113eea200c5d4651d1c61d8dc7e0fea":
            raise ValueError("source identity changed")
        if value["native_artifact_sha256"]!="eaa60f26325673ce6c482d613bd36bdae0f232639b9a698b522f3112098e8468":
            raise ValueError("native artifact changed")
        if value["case"]+".json"!=spec["name"]:
            raise ValueError("case identity mismatch")
        if len(value["parameters_before"])!=37212 or len(value["parameters_after"])!=37212:
            raise ValueError("incomplete parameters")
        loaded.append((spec,value))
    expected_hex={"call_a":"0x1.843e15efdb939p-3","call_u":"0x1.0ec91c9518fedp-2","call_w":"0x1.6132d75e4d1fdp-3","dt_floor":"0x1.999999999999ap-5","dt_range":"0x1.e666666666666p-1","epsilon":"0x1.0c6f7a0b5ed8dp-20","residual":"0x1.6a09e667f3bcdp-1","threshold":"0x1.a666666666666p-1"}
    if set(module.C)!=set(expected_hex) or any(float(v.lo).hex()!=expected_hex[k] for k,v in module.C.items()):
        raise ValueError("frozen binary64 constant identity changed")
    constants={}
    for name,value in module.C.items():
        if value.lo!=value.hi or Decimal.from_float(float(value.lo))!=value.lo:
            raise ValueError("source constant is not an exact binary64 value")
        numerator,denominator=value.lo.as_integer_ratio()
        constants[name]={"binary64_hex":float(value.lo).hex(),
                         "numerator_decimal":str(numerator),"denominator_decimal":str(denominator),
                         "exact_decimal":str(value.lo)}
    cache,records={},[]
    def endpoint(parameters,value):
        identity=digest(canonical({"parameters":parameters,"rows":value["rows"],
            "initial_state":value["initial_state"],"targets":value["targets"]}))
        if identity not in cache:
            before=time.perf_counter_ns()
            result=module.objective(parameters,value["rows"],value["initial_state"],value["targets"])
            cache[identity]={"result":result,"wall_ns":time.perf_counter_ns()-before}
            print(json.dumps({"event":"endpoint_completed","identity":identity,"loss":result["loss"]}),flush=True)
        return identity,cache[identity]["result"]
    for spec,value in loaded:
        try:
            before_id,before=endpoint(value["parameters_before"],value)
            after_id,after=endpoint(value["parameters_after"],value)
            old=module.Interval(Decimal(before["loss"]["lower"]),Decimal(before["loss"]["upper"]))
            new=module.Interval(Decimal(after["loss"]["lower"]),Decimal(after["loss"]["upper"]))
            reduction=old-new
            rate=int(value["rate_q40_decimal"])
            native_old=int(value["native_loss_before_q40_decimal"])
            native_new=int(value["native_loss_after_q40_decimal"])
            identity=rate==0
            if identity:
                ok=(value["parameters_before"]==value["parameters_after"] and before_id==after_id and native_old==native_new)
            else:
                ok=(rate>0 and native_old-native_new>=32 and reduction.lo>0)
            records.append({"case":value["case"],"ok":ok,"zero_rate_identity":identity,
                "continuous_endpoint_descent_proved":not identity and reduction.lo>0,
                "request_file_sha256":spec["sha256"],"request_file_bytes":spec["bytes"],
                "native_request_sha256":value["request_sha256"],"native_output_sha256":value["output_sha256"],
                "before_endpoint_id":before_id,"after_endpoint_id":after_id,
                "continuous_reduction":reduction.record(),"rate_q40_decimal":str(rate),
                "native_reduction_q40_decimal":str(native_old-native_new),
                "native_loss_before_q40_decimal":str(native_old),
                "native_loss_after_q40_decimal":str(native_new),
                "native_minus_real_before":(module.Interval.ratio(native_old,module.Q)-old).record(),
                "native_minus_real_after":(module.Interval.ratio(native_new,module.Q)-new).record(),
                "f64_minus_real_before":(module.Interval.binary64(value["f64_loss_before"])-old).record(),
                "f64_minus_real_after":(module.Interval.binary64(value["f64_loss_after"])-new).record()})
        except Exception as error:
            records.append({"case":value["case"],"ok":False,"error_type":type(error).__name__,
                            "error":str(error),"traceback":traceback.format_exc()})
    ok=(len(records)==12 and all(row["ok"] for row in records)
        and sum(row.get("zero_rate_identity",False) for row in records)==2
        and sum(row.get("continuous_endpoint_descent_proved",False) for row in records)==10)
    result={"schema":"hepta.native-update.interval-endpoints.v1","ok":ok,
        "records":records,"unique_evaluated_endpoints":len(cache),"endpoints":cache,
        "arithmetic":{"source_sha256":INTERVAL_SOURCE_SHA,"precision_decimal_digits":80,
                      "source_constants":constants,"phi_degree":64,"phi_tail_upper":str(module.PHI_TAIL)},
        "runtime":{"python":sys.version,"platform":platform.platform(),
                   "wall_ns":time.perf_counter_ns()-started,"provider":"established_by_external_router_receipt"},
        "scope":"Twelve frozen Q40 model/data pairs; real-arithmetic extension of frozen binary64 constants. Strict finite-objective descent or zero-step identity. No held-out quality, global convergence, all-parameter training, production adoption, or RSI conclusion."}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
    if len(raw)>4*1024*1024:
        raise ValueError("result exceeds the existing per-file resource limit")
    Path("interval_update_result.json").write_bytes(raw)
    print(json.dumps({"ok":ok,"records":len(records),"endpoints":len(cache),
                      "artifact_bytes":len(raw),"artifact_sha256":digest(raw)}),flush=True)
    return 0 if ok else 1
if __name__=="__main__":
    raise SystemExit(run())

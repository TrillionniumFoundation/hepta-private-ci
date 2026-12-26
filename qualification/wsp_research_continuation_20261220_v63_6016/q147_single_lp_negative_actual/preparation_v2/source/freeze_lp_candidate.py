"""SOURCE_ONLY: freeze the sole LP endpoint, quantizing Q147 and never B49."""
import copy
import gzip
import hashlib
import json
import struct
from fractions import Fraction as F
import exact_f32_round as rounding
import load_shared_problem as common


def need(ok,message):
    if not ok:raise ValueError(message)


def canonical_without_Q(model):
    value=copy.deepcopy(model)
    net=value["network"]
    need(len(net["w2"])==len(net["b2"])==4 and all(len(r)==48 for r in net["w2"]),
         "original 4 by 49 head")
    for row in range(3):
        net["w2"][row]=[0.0]*48
        net["b2"][row]=0.0
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def freeze_once(np,e6_model,compiled,endpoint,record_coordinate,write_bytes,
                read_written,write_json,check_budget,count):
    need(count.get("candidate_freeze_started",0)==0,"one candidate endpoint")
    need(isinstance(endpoint,np.ndarray) and endpoint.shape==(148,)
         and endpoint.dtype.str=="<f8" and np.isfinite(endpoint).all(),
         "sole finite original F64 vector")
    count["candidate_freeze_started"]=1
    before=common.head(np,e6_model)
    old_B=compiled["theta0"][147:].tobytes()
    need(before[147:].tobytes()==old_B,"original E6/COMMON B49 words")
    need(canonical_without_Q(e6_model)==canonical_without_Q(compiled["model"]),
         "all inherited non-Q fields equal original R3")
    count["input_E6_head_word_checks"]=196
    point=endpoint[:147].tobytes()
    write_bytes("CANDIDATE_INPUT_Q147.f64le",point)
    raw32=bytearray();raw64=bytearray()
    for j in range(147):
        check_budget("unique_candidate_RN32",j)
        w=struct.unpack_from("<Q",point,j*8)[0]
        count["candidate_RN32_coordinates_started"]=count.get("candidate_RN32_coordinates_started",0)+1
        q=rounding.round_f64_word_to_f32(w)
        rounding.verify_nearest_even(w,q)
        lifted=rounding.lift_f32_word_to_f64(q)
        raw32.extend(struct.pack("<I",q));raw64.extend(struct.pack("<Q",lifted))
        record_coordinate({"coordinate":j,"input_F64_word":format(w,"016x"),
                           "output_F32_word":format(q,"08x"),
                           "exact_lift_F64_word":format(lifted,"016x"),
                           "independent_nearest_even_passed":True,
                           "B49_quantized":False})
        count["candidate_RN32_coordinates_completed"]=count.get("candidate_RN32_coordinates_completed",0)+1
    raw32=bytes(raw32);raw64=bytes(raw64)
    write_bytes("CANDIDATE_Q147.f32le",raw32)
    write_bytes("CANDIDATE_Q147_EXACT_LIFT.f64le",raw64)
    actual=np.frombuffer(raw32,dtype="<f4").astype("<f8")
    need(actual.shape==(147,) and actual.tobytes()==raw64,"actual all147 exact F32-to-F64 lifts")
    count["actual_F32_F64_lift_word_checks"]=147
    candidate=copy.deepcopy(e6_model)
    for action in range(3):
        candidate["network"]["w2"][action]=[float(x) for x in actual[action*49:action*49+48]]
        candidate["network"]["b2"][action]=float(actual[action*49+48])
    need(canonical_without_Q(candidate)==canonical_without_Q(e6_model),"all non-Q unchanged")
    payload=json.dumps(candidate,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    packed=gzip.compress(payload,compresslevel=9,mtime=0)
    need(len(payload)<=1<<20 and len(packed)<=1<<20,"one bounded complete checkpoint")
    write_bytes("QUARANTINED_CANDIDATE_MODEL.json.gz",packed)
    count["complete_checkpoint_artifacts_written"]=1
    reread=read_written("QUARANTINED_CANDIDATE_MODEL.json.gz")
    need(reread==packed,"actual full stored gzip bytes")
    model=json.loads(gzip.decompress(reread))
    theta=common.head(np,model)
    need(theta.tobytes()==raw64+old_B,"actual all196 stored head words")
    need(theta[147:].tobytes()==before[147:].tobytes(),"B49 original F64 preserved")
    need(canonical_without_Q(model)==canonical_without_Q(e6_model),"complete non-Q readback")
    write_bytes("CANDIDATE_HEAD196.f64le",theta.tobytes())
    count["candidate_head_readback_word_checks"]=196
    count["fixed_B49_readback_word_checks"]=49
    count["candidate_freeze_completed"]=1
    report={"checkpoint_sha256":hashlib.sha256(packed).hexdigest(),
            "checkpoint_bytes":len(packed),"Q147_f32_sha256":hashlib.sha256(raw32).hexdigest(),
            "Q147_exact_lift_sha256":hashlib.sha256(raw64).hexdigest(),
            "head196_f64_sha256":hashlib.sha256(theta.tobytes()).hexdigest(),
            "original_B49_f64_sha256":hashlib.sha256(old_B).hexdigest(),
            "Q147_rounding_calls":147,"B49_rounding_calls":0,
            "all_non_Q_fields_unchanged":True,"stored_head196_readback_passed":True,
            "candidate_is_quarantined":True,"deployment_eligible":False,
            "Actor_or_DP_or_native_calls":0}
    write_json("CANDIDATE_STORAGE_RESULT.json",report)
    return theta,tuple(F.from_float(float(x)) for x in actual),report

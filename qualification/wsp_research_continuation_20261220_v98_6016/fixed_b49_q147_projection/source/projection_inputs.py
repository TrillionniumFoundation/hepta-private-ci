"""Fixed original input/record binder, extracted without numerical execution.

Eight helper function ASTs and the entire source input-binding/record-building
block are identical to the completed V97 exact ray producer. The old entrypoint,
resource setup, ray candidate selection and execution are not imported.
"""
import ast
import copy
import gzip
import hashlib
import json
import struct
from fractions import Fraction as F

import ray_exact as CORE

def need(ok, text):
    if not ok:
        raise ValueError(text)

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()

def finite_json(raw):
    def reject(value):
        raise ValueError("nonfinite JSON: "+value)
    return json.loads(raw, parse_constant=reject)

def npy_row(raw, rows, index):
    need(raw[:6] == b"\x93NUMPY" and raw[6:8] in (b"\x01\x00", b"\x02\x00"), "fixed ordinary NPY header")
    width = 2 if raw[6] == 1 else 4
    length = int.from_bytes(raw[8:8+width], "little")
    need(length <= 4096, "bounded NPY header")
    start = 8+width+length
    header = ast.literal_eval(raw[8+width:start].decode("latin1"))
    need(set(header) == {"descr", "fortran_order", "shape"} and header["descr"] == "<f8"
         and header["fortran_order"] is False and header["shape"] == (rows,49), "original H49 shape and order")
    need(len(raw) == start+rows*49*8 and 0 <= index < rows, "complete fixed NPY extent/index")
    row = raw[start+index*392:start+(index+1)*392]
    values = CORE.words64(row,49)
    need(values[-1] == 1 and all(abs(v) <= 1 for v in values), "original bounded H49 row")
    return values

def first_legal(values, mask):
    need(len(values) == len(mask) == 6 and all(type(x) is bool for x in mask) and any(mask), "legal saved score axis")
    action = next(i for i in range(6) if mask[i])
    for i in range(action+1,6):
        if mask[i] and values[i] > values[action]:
            action = i
    return action

def head_bytes(model):
    need(model["schema"] == "joint-policy-v1" and model["head_dimensions"] == [85,48,4], "original complete model schema")
    n = model["network"]
    need(set(n) == {"w1","b1","w2","b2"} and len(n["w2"]) == 4
         and all(len(row) == 48 for row in n["w2"]) and len(n["b2"]) == 4, "original head shape")
    raw = b"".join(struct.pack("<d",x) for row in n["w2"] for x in row)+b"".join(struct.pack("<d",x) for x in n["b2"])
    CORE.words64(raw,196)
    return raw

def attach_body(parent, raw):
    values = [struct.unpack_from("<d",raw,8*i)[0] for i in range(196)]
    model = copy.deepcopy(parent)
    model["network"]["w2"] = [values[48*r:48*(r+1)] for r in range(4)]
    model["network"]["b2"] = values[192:]
    need(head_bytes(model) == raw, "complete serialized head words")
    inverse = copy.deepcopy(model)
    inverse["network"]["w2"] = parent["network"]["w2"]
    inverse["network"]["b2"] = parent["network"]["b2"]
    need(encoded(inverse) == encoded(parent), "all non-head fields protected and canonical inverse exact")
    return model


def load_original_problem(cfg, payload, budget):
    parent_body, fixed_b, endpoint = payload["parent_body"],payload["b_body"],payload["q147"]
    parent_q = CORE.body_to_q147(parent_body)
    need(pin(parent_q) == cfg["parent_q147"], "original E6 Q147 center")
    need(all(parent_body[i*8:(i+1)*8] == fixed_b[i*8:(i+1)*8] for i in CORE.Q_INDICES), "B endpoint preserves every Q word")
    qbody = CORE.replace_q147(parent_body,endpoint)
    qb = CORE.replace_q147(fixed_b,endpoint)
    factorial_cfg = finite_json(payload["factorial_protocol"])
    need(pin(qbody) == {k:factorial_cfg["endpoints"]["q"][k] for k in ("bytes","sha256")}
         and pin(qb) == {k:factorial_cfg["endpoints"]["qb"][k] for k in ("bytes","sha256")}, "same prior Q and QB endpoint bodies")
    norms = {"Q":CORE.squared_distance(parent_q,endpoint),"B":CORE.squared_distance(parent_body,fixed_b)}
    radii = tuple(F(v) for v in cfg["original_squared_radii"])
    need(norms["Q"] == F(factorial_cfg["endpoints"]["q"]["norm2"])
         and norms["B"] == F(factorial_cfg["endpoints"]["b"]["norm2"])
         and all(norms["Q"]+norms["B"] <= r for r in radii), "original joint endpoint norm/radii")
    parent_expanded = gzip.decompress(payload["full_parent"])
    need(len(parent_expanded) <= 1024**2, "bounded complete parent expansion")
    parent_model = finite_json(parent_expanded)
    need(head_bytes(parent_model) == parent_body and pin(encoded(parent_model)) == cfg["parent_canonical"], "complete E6 checkpoint and head binding")
    data = finite_json(payload["dataset"])
    need(data["worlds"] == 177 and data["states"] == 76984 and data["confirmation_data_used"] is False, "retained development scope")
    masks = payload["masks"]
    need(len(masks) == 76984*6 and all(v in (0,1) for v in masks), "whole original legal mask bytes")
    teacher = finite_json(payload["teacher_axis"])
    need(len(teacher) == 1236 and len(payload["teacher_hidden"]) == 1236*48*8
         and len(payload["teacher_b_scores"]) == len(payload["teacher_qb_scores"]) == 1236*6*8, "whole fixed teacher axis")
    records = []
    for i,axis in enumerate(teacher):
        budget()
        h = CORE.words64(payload["teacher_hidden"][i*384:(i+1)*384],48)+(F(1),)
        b_scores = payload["teacher_b_scores"][i*48:(i+1)*48]
        qb_scores = payload["teacher_qb_scores"][i*48:(i+1)*48]
        need(b_scores[32:] == qb_scores[32:], "original fixed B terminal score bytes")
        desired, legal = axis["teacher"],axis["mask"]
        need(first_legal(CORE.words64(b_scores,6),legal) == desired, "original B teacher preservation")
        records.append(("teacher",str(i),h,b_scores,qb_scores,desired,legal))
    cases = {c["name"]:c for c in data["cases"]}
    for point in cfg["first_divergence_points"]:
        name, local, global_index, desired = (point[k] for k in ("name","local_index","global_index","desired"))
        case = cases[name]
        need(case["start"]+local == global_index and 0 <= local < case["states"], "fixed original state indices")
        features = payload["features_"+name]
        need(pin(features) == {k:case["features"][k] for k in ("bytes","sha256")}, "dataset binds complete original feature file")
        h = npy_row(features,case["states"],local)
        cause = finite_json(payload["causal_"+name])
        need(cause["name"] == name and cause["states"] == case["states"], "fixed causal world")
        hits = [row for law in cause["laws"].values() for row in law["negative_contributors"]
                if row["state_index"] == local and row["global_state_index"] == global_index]
        need(bool(hits), "original saved negative first divergence")
        def score_raw(row,role):
            return b"".join(struct.pack("<d",x) for x in row["scores"][role])
        for row in hits:
            need(all(row["actions"][r] == desired for r in ("parent","q","b"))
                 and row["actions"]["qb"] != desired, "same fixed common decision target")
            need(all(score_raw(row,r) == score_raw(hits[0],r) for r in ("parent","q","b","qb")), "law-independent retained returned score words")
        legal = [bool(v) for v in masks[global_index*6:(global_index+1)*6]]
        need(all(first_legal(CORE.words64(score_raw(hits[0],r),6),legal) == hits[0]["actions"][r]
                 for r in ("parent","q","b","qb")), "original legal masks and actual endpoint actions")
        records.append(("first_five",name+":"+str(local),h,score_raw(hits[0],"b"),score_raw(hits[0],"qb"),desired,legal))
        need(score_raw(hits[0],"b")[32:] == score_raw(hits[0],"qb")[32:], "fixed B terminal words on first divergence")
    need(len(records) == 1241, "fixed 1236+5 state rows")
    return dict(records=records, parent_body=parent_body, fixed_b=fixed_b,
                target_q=endpoint, parent_q=parent_q, parent_model=parent_model,
                endpoint_norms=norms, squared_radii=radii)

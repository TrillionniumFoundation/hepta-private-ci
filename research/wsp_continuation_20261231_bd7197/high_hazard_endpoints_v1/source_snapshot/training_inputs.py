"""Original fixed TRAIN inputs and four-word endpoint construction.
No exposed evaluation row is accepted by this loader.
"""
from fractions import Fraction
from contextlib import ExitStack
import gzip, hashlib, io, json, math, struct
import numpy as np
PINS = {
 "TRAIN_EPISODES.jsonl.gz":"4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea",
 "TRAIN_FIELDS.npz":"4c0ebc1168033f79994a5dafa733b144a79ce05af2444027c3cdfbc3073f0c06",
 "ORIGINAL_CONSTRAINTS.json":"9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4",
 "ORIGINAL_FIELDS.npz":"e74696c55170d88fe2bbf6de8f4940ef2e6dedb7f22a44fbf0e123bf9d8c5ec5",
 "POSTERIOR_FIT_RESULT.json":"2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718",
 "POSTERIOR_FIELDS.npz":"b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade",
 "POSTERIOR_JOINT.npy":"d3cd33ec3d5aeb726b67a1b59d3289c70b98925156cb44878460880c31949358",
 "HCSN_FIELDS.npz":"2a688d9d69d057ec253fb463a53f78b13e4acbc901ac25621c754c309b2797ee",
 "EWMA_FIELDS.npz":"22be685859e7083ba52e1b1249a5eb13367a005aeeef067a2d070cab119d9261"
}
CANDIDATE = {
 "hcsn":"3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff",
 "ewma":"8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e"
}
PARENT = {
 "hcsn":"e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5",
 "ewma":"34ab9a89305be149b0f6ef73bc2b65a68261d66ffa68f72c11f96aa89fb22e6c"
}
Q_PAYLOAD_SHA = "e6807c20d377c5b8417056df2a90205b1be6e2219e8d7146f6c83d89b59c3b2d"
COUNTS={}
CHECK=lambda:None
def need(ok,message):
    if not ok: raise ValueError(message)
def sha(b): return hashlib.sha256(b).hexdigest()
def configure(counts,check):
    global COUNTS,CHECK
    COUNTS, CHECK=counts,check

def ieee(word, exponent_bits, fraction_bits, bias):
    sign = -1 if word >> (exponent_bits + fraction_bits) else 1
    exponent = (word >> fraction_bits) & ((1 << exponent_bits) - 1)
    mantissa = word & ((1 << fraction_bits) - 1)
    need(exponent != (1 << exponent_bits) - 1, "Finite IEEE payload")
    if exponent:
        mantissa |= 1 << fraction_bits
        power = exponent - bias - fraction_bits
    else:
        power = 1 - bias - fraction_bits
    v = (Fraction(mantissa << power) if power >= 0
         else Fraction(mantissa, 1 << -power))
    return sign * v

def f32_matrix(raw):
    need(len(raw) == 384, "Two by 48 original F32 bytes")
    words = list(struct.unpack("<96I", raw))
    values = [ieee(w, 8, 23, 127) for w in words]
    COUNTS["field_f32_fraction_decodes"] += 96
    return [values[:48], values[48:]], [words[:48], words[48:]]

def array(np, container, key, shape, dtype):
    a = container[key]
    need(isinstance(a, np.ndarray) and a.shape == shape and a.dtype.str == dtype,
         "Original array shape/dtype: " + key)
    need(a.flags.c_contiguous and not a.dtype.hasobject, "Original C-order nonobject array")
    a.flags.writeable = False
    COUNTS["npz_arrays_decoded"] += 1
    return a

def consume_npz(np, raw, name):
    z = np.load(io.BytesIO(raw[name]), allow_pickle=False)
    COUNTS["npz_containers_opened"] += 1
    return z

def check_structure(w, p, words):
    need(all(w[0][j] == -w[1][j] and p[0][j] == -p[1][j] for j in range(48)),
         "Numerically centered finite candidate and parent")
    need(all(p[k][j] == 0 for k in (0, 1) for j in range(24, 48)), "Zero parent q columns")
    for j in range(12):
        u, v = 24 + 2*j, 25 + 2*j
        x = w[1][u]
        need(x >= 0 and w[0][u] == -x and w[1][v] == -x and w[0][v] == x,
             "Stored nonnegative antisymmetric q pair")
    word = words[1][46]
    need(word == 0x80000000 or 0 <= word <= 0x7f7fffff, "Actual finite nonnegative half word")
    return word

def load_training(raw, ray, parse_json):
    CHECK()
    with gzip.GzipFile(fileobj=io.BytesIO(raw["TRAIN_EPISODES.jsonl.gz"])) as stream:
        expanded=stream.read((4<<20)+1)
        need(len(expanded)<=4<<20 and stream.read(1)==b"", "Bounded original training bytes")
    records=[parse_json(line) for line in expanded.splitlines()]
    COUNTS["training_json_rows_decoded"]=len(records)
    need(len(records)==384 and all(r["split"]=="train" for r in records),"Exactly original TRAIN")
    need(all(type(r["row_id"]) is int for r in records) and len({r["row_id"] for r in records})==384,
         "Unique original TRAIN identities")
    old,fit=parse_json(raw["ORIGINAL_CONSTRAINTS.json"]),parse_json(raw["POSTERIOR_FIT_RESULT.json"])
    q=np.load(io.BytesIO(raw["POSTERIOR_JOINT.npy"]),allow_pickle=False)
    COUNTS["standalone_npy_arrays_decoded"]+=1
    need(isinstance(q,np.ndarray) and q.shape==(384,24) and q.dtype.str=="<f8"
         and q.flags.c_contiguous and not q.dtype.hasobject,"Original F64 joint")
    q.flags.writeable=False
    need(sha(q.tobytes())==Q_PAYLOAD_SHA and np.isfinite(q).all() and np.all(q>0)
         and np.max(np.abs(q.sum(axis=1)-1))<=1e-12,"Original joint identity/finite normalization")
    q_rms=fit["probes"]["hcsn"]["rms"][24:]
    need(len(q_rms)==24 and q_rms==fit["probes"]["ewma"]["rms"][24:],"Shared original q RMS")
    result={}
    with ExitStack() as stack:
        z={name:stack.enter_context(consume_npz(np,raw,name)) for name in
           ("TRAIN_FIELDS.npz","ORIGINAL_FIELDS.npz","POSTERIOR_FIELDS.npz","HCSN_FIELDS.npz","EWMA_FIELDS.npz")}
        for rep in ("hcsn","ewma"):
            CHECK()
            plan,saved=old["probes"][rep],fit["probes"][rep]
            ids,signs=plan["constraint_row_indices"],plan["constraint_signs"]
            row_ids,roles=plan["constraint_row_ids"],plan["constraint_roles"]
            mu=plan["required_margins"]
            need(all(type(v) is list and len(v)==354 for v in (ids,signs,row_ids,roles,mu)),
                 "Exactly 354 unchanged protection rows")
            need(all(type(i) is int and 0<=i<384 for i in ids) and len(set(ids))==354,"Original indices")
            need(all(type(v) is int and v in (-1,1) for v in signs),"Original signs")
            need(all(type(v) is int for v in row_ids) and len(set(row_ids))==354
                 and [records[i]["row_id"] for i in ids]==row_ids,"Original row order")
            need(all(r in row_ids for r in (24220104,24220105)),"Keep original wrong-sign rows")
            need(plan["selected_seeds"]==[12010000,12010004,12010007,12010010],"Original TRAIN selection")
            for left,right in (("constraint_row_indices","old_constraint_row_indices"),
                               ("constraint_row_ids","old_constraint_row_ids"),
                               ("constraint_signs","constraint_signs"),
                               ("constraint_roles","constraint_roles"),("required_margins","required_margins")):
                need(plan[left]==saved[right],"Original constraint "+left)
            rms=np.asarray(plan["rms"]+q_rms,dtype="<f8")
            need(len(plan["rms"])==24 and rms.shape==(48,)
                 and rms.tobytes()==np.asarray(saved["rms"],dtype="<f8").tobytes()
                 and np.isfinite(rms).all() and np.all(rms>0),"Original unchanged RMS")
            train=array(np,z["TRAIN_FIELDS.npz"],rep+"_prior",(2,24),"<f4")
            prior24=array(np,z["ORIGINAL_FIELDS.npz"],rep+"_prior",(2,24),"<f4")
            posterior=array(np,z["POSTERIOR_FIELDS.npz"],rep+"_prior",(2,48),"<f4")
            own=z[rep.upper()+"_FIELDS.npz"]
            parent=array(np,own,rep+"_prior",(2,48),"<f4")
            old_candidate=array(np,own,rep+"_joint_candidate",(2,48),"<f4")
            pb,wb=parent.tobytes(),old_candidate.tobytes()
            need(sha(pb)==PARENT[rep] and sha(wb)==CANDIDATE[rep],"Original actual field identities")
            need(pb==posterior.tobytes() and parent[:,:24].tobytes()==train.tobytes()==prior24.tobytes(),
                 "Original parent agreement")
            need(parent[:,24:].tobytes()==bytes(192),"Parent posterior bytes are positive zero")
            w,words=f32_matrix(wb);p,_=f32_matrix(pb)
            first=check_structure(w,p,words)
            rp=ray["probes"][rep]
            need(rp["original_a_pass"] is True and rp["has_strictly_larger_F32_half"] is True
                 and first==int(rp["first"]["half_word"],16)==int(rp["original_half_word"],16)
                 and rp["original_candidate_sha256"]==sha(wb) and rp["original_parent_sha256"]==sha(pb),
                 "Actual admitted ray starts at this exact original field")
            h=np.asarray([r["features"][rep] for r in records],dtype="<f8")
            need(h.shape==(384,24) and np.isfinite(h).all() and np.max(abs(h))<=1+2e-12,
                 "Original bounded TRAIN features")
            need(sha(h.tobytes())==rp["stored_training_feature_F64_sha256"]
                 and sha(rms.tobytes())==rp["original_rms_F64_sha256"],"Actual ray feature/RMS identities")
            design=np.concatenate((h,q),axis=1)[np.asarray(ids,dtype=np.int64)]
            need(design.shape==(354,48) and np.isfinite(design).all(),"Original protected design")
            m=np.asarray(mu,dtype="<f8");s=np.asarray(signs,dtype=np.int64)
            need(np.isfinite(m).all() and np.all(m>=0),"Original unscaled nonnegative margins")
            for a in (rms,design,m,s):a.flags.writeable=False
            result[rep]=dict(parent=parent,parent_bytes=pb,old_candidate=old_candidate,
                old_candidate_bytes=wb,original_word=first,design=design,signs=s,required=m,rms=rms,
                protected_ids=row_ids,protected_roles=roles)
            COUNTS["protected_rows_constructed"]+=354
            COUNTS["training_feature_values_consumed"]+=384*24
    need(COUNTS["npz_arrays_decoded"]==10 and COUNTS["npz_containers_opened"]==5
         and COUNTS["protected_rows_constructed"]==708,"Fixed original input counts")
    return result

def materialize_endpoint(rep, item, ray):
    CHECK()
    rp=ray["probes"][rep]
    last=int(rp["last"]["half_word"],16)
    expected={"hcsn":0x3c0338af,"ewma":0x3c2e248a}[rep]
    need(last==expected and item["original_word"]<last<=0x7f7fffff,"Only the frozen maximum endpoint")
    effective=2*ieee(last,8,23,127)
    need(effective==Fraction(rp["last"]["effective_a_exact"])
         and effective<=Fraction(rp["interval_upper_exact"]),"Saved maximal legal F32 coefficient")
    words=list(struct.unpack("<96I",item["old_candidate_bytes"]))
    original=tuple(words)
    COUNTS["candidate_materialization_attempts"]+=1
    for index,value in ((46,last^0x80000000),(47,last),(94,last),(95,last^0x80000000)):
        words[index]=value
    changed=[i for i,(a,b) in enumerate(zip(original,words)) if a!=b]
    need(changed==[46,47,94,95] and all(words[i]==original[i] for i in range(96) if i not in changed),
         "Exactly the four declared original words change")
    candidate_bytes=struct.pack("<96I",*words)
    candidate=np.frombuffer(candidate_bytes,dtype="<f4").reshape(2,48)
    candidate.flags.writeable=False
    w,wm=f32_matrix(candidate_bytes);p,_=f32_matrix(item["parent_bytes"])
    need(check_structure(w,p,wm)==last,"New field preserves centered/nonnegative antisymmetric structure")
    metric=sum(Fraction.from_float(float(item["rms"][j]))*
               abs(w[1][j]-w[0][j]-p[1][j]+p[0][j]) for j in range(48))
    need(metric<=4 and metric==Fraction(rp["fixed_other46_L1_exact"])+
         Fraction(rp["pair_rms_sum_exact"])*effective,"Original anchored RMS budget")
    COUNTS["candidate_materializations_completed"]+=1
    COUNTS["changed_original_f32_words"]+=4
    item.update(candidate=candidate,candidate_bytes=candidate_bytes)
    return dict(representation=rep,old_sha256=sha(item["old_candidate_bytes"]),
        parent_sha256=sha(item["parent_bytes"]),candidate_sha256=sha(candidate_bytes),
        endpoint_half_word=rp["last"]["half_word"],effective_a_exact=str(effective),
        changed_word_indices=changed,unchanged_other_words=92,original_parent_metric_L1_exact=str(metric),
        original_parent_metric_budget=4,selection_rule="sole maximum legal halfword from admitted TRAIN-only ray",
        exposed_panel_rows_read_at_selection=COUNTS["exposed_1536_rows_decoded"],
        production_adopted=False)

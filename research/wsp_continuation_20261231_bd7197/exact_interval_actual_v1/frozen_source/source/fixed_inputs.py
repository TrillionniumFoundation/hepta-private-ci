"""Frozen design recovery; no labels, latent values or old scores before seal."""
import hashlib, math, struct
from consumer_io import need, digest, loads, archive, small_npz, npy_payload
from label_gate import project, train_before_labels
from interval_math import decode_word, add

ARMS = ("ORIGINAL_JOINT", "ORIGINAL_INDEPENDENT", "GAUSSIAN_MARGINAL_ONLY",
        "GAUSSIAN_INDEPENDENT", "GAUSSIAN_JOINT_PUSHFORWARD")
FAMILIES = ("markov_iid", "markov_high_hazard")
NEW = ("hcsn_kkt_l1", "hcsn_kkt_l2")
BASE = ("hcsn_parent", "hcsn_nonnegative_residual", "hcsn_mixed_sign_control")
METHODS = BASE + NEW
PAIRS = tuple((n,b) for n in NEW for b in BASE) + (("hcsn_kkt_l2","hcsn_kkt_l1"),)
PREFIX = "package/actual_once/science/"
PINS = {
 "stage_a":{"bytes":748086,"sha256":"6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"},
 "exposed64":{"bytes":2618199,"sha256":"2ca2d20286aec256cd675d6f01577b477de5d5dfe03f850033d267adf83236dc"},
 "l1":{"bytes":384,"sha256":"f49753b6379fe87a5ae2655ca6ca5fd80a63131e0cf3e16b6191b5ea8de0f65f"},
 "l2":{"bytes":384,"sha256":"f441055f3a1f3bf830a7a154866ee25f9018bf8cb4a76780c4625040f5fd4571"},
 "baseline_cache":{"bytes":192163,"sha256":"0039b9f8f1bc565dda3344f061a97cd4db73c77a201e4a0d3bd4dfcb54cae2d0"}}
SAVED = {
 "PREDICTION_ROWS.jsonl":{"bytes":1518389,"sha256":"6a69121868420527a6c1a978403357de0fd6c6d5c421959570bbc70663a8cca4"},
 "EVALUATION_ROWS.jsonl":{"bytes":156110,"sha256":"986a8179366f62120daca9d0e15cd834a03f5bb299e36a41fbb7bd0b2f881f0a"},
 "PREDICTION_SEAL.json":{"bytes":2821,"sha256":"4cf74101e8ab737dd9787b8dfb54f224293070503b6342471fecbc7df965c90a"}}
Q_SHA = "e6807c20d377c5b8417056df2a90205b1be6e2219e8d7146f6c83d89b59c3b2d"
BASE_FIELDS = {
 "hcsn_parent":("POSTERIOR_FIELDS.npz","hcsn_prior.npy","e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5"),
 "hcsn_nonnegative_residual":("HCSN_FIELDS.npz","hcsn_joint_candidate.npy","3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff"),
 "hcsn_mixed_sign_control":("POSTERIOR_FIELDS.npz","hcsn_posterior_probe.npy","d6da1a416a44e6f2fa7817b587db7cb6643c78e84f2d2291a33ea6c55d0df8cd")}

def projected_rows(raw,count,keys):
    lines=raw.splitlines(keepends=True)
    need(len(lines)==count and all(0<len(s)<=65536 and s.endswith(b"\n") for s in lines),
         "EXACT_PROJECTED_ROWS")
    return tuple(project(s,frozenset(keys)) for s in lines)

def json_number_bytes(value):
    need(type(value) in (int,float),"ORIGINAL_JSON_FEATURE_NUMBER")
    x=float(value);need(math.isfinite(x),"FINITE_JSON_F64")
    return struct.pack("<d",x)

def hex_number_bytes(text):
    need(type(text) is str and 1<=len(text)<=64,"ORIGINAL_HEX_FEATURE")
    x=float.fromhex(text)
    need(math.isfinite(x) and x.hex()==text,"CANONICAL_F64_HEX")
    return struct.pack("<d",x)

def bind(raws,baseline_requirement,guard,counts):
    need(set(raws)==set(PINS) and all(digest(raws[k])==v for k,v in PINS.items()),
         "ALL_FIVE_ORIGINAL_INPUT_BYTES")
    guard()
    stage=archive(raws["stage_a"],count=30,byte_cap=8<<20)
    exposed=archive(raws["exposed64"],count=151,byte_cap=12<<20)
    cache=archive(raws["baseline_cache"],count=8,byte_cap=8<<20)
    add(counts,"zip_members_crc_read",189)
    need(set(cache)==set(baseline_requirement["members"]) and all(
        digest(cache[n])==d for n,d in baseline_requirement["members"].items()),
        "EIGHT_ORIGINAL_BASELINE_MEMBER_IDENTITIES")
    descriptors=loads(stage["inputs/INPUT_DESCRIPTORS.json"])
    data={n:stage["inputs/"+n] for n in descriptors["data"]}
    need(len(data)==9 and all(digest(data[n])==d for n,d in descriptors["data"].items()),
         "ORIGINAL_NINE_STAGE_INPUTS")
    train,train_raw,expanded=train_before_labels(data["TRAIN_EPISODES.jsonl.gz"])
    add(counts,"train_feature_projection_rows",384)
    qraw=npy_payload(data["POSTERIOR_JOINT.npy"],(384,24),"<f8")
    need(hashlib.sha256(qraw).hexdigest()==Q_SHA,"SAVED_Q_PAYLOAD")
    qbits=struct.unpack("<9216Q",qraw)
    need(all(0<b<0x7ff0000000000000 for b in qbits),"POSITIVE_FINITE_Q_WORDS")
    archives={n:small_npz(data[n]) for n in ("POSTERIOR_FIELDS.npz","HCSN_FIELDS.npz")}
    base_raw={}
    for name,(z,n,sha) in BASE_FIELDS.items():
        b=npy_payload(archives[z][n],(2,48),"<f4")
        need(digest(b)==dict(bytes=384,sha256=sha),"BASE_FIELD_BYTE_IDENTITY")
        base_raw[name]=b
    fields={}
    for name,role in zip(NEW,("l1","l2")):
        b=raws[role]
        a=tuple(decode_word(x,32) for x in struct.unpack("<96I",b))
        add(counts,"new_F32_words_exactly_decoded",96)
        need(all(a[j]==-a[48+j] for j in range(48)),"CENTERED_FIXED_FIELD")
        need(all(a[48+j]>=0 and a[48+j]==-a[48+j+1] for j in range(24,48,2)),
             "TWELVE_FIXED_NONNEGATIVE_COEFFICIENTS")
        current=base_raw["hcsn_nonnegative_residual"]
        need(b[:96]==current[:96] and b[192:288]==current[192:288],"OLD48_UNCHANGED_BITS")
        fields[name]=a
    for name,pin in SAVED.items():
        need(digest(exposed[PREFIX+name])==pin,"ORIGINAL_EXPOSED_MEMBER_PIN")
    pred=projected_rows(exposed[PREFIX+"PREDICTION_ROWS.jsonl"],64,
                       ("schema","flow","label_access","old_features","designs"))
    old_train=projected_rows(cache["TRAIN_PREDICTIONS.jsonl"],384,
                            ("schema","index","row_id","design_sha256"))
    old_exposed=projected_rows(cache["EXPOSED_PREDICTIONS.jsonl"],64,
                              ("schema","index","flow","design_sha256"))
    add(counts,"exposed_feature_projection_rows",64)
    add(counts,"cached_identity_only_projection_rows",448)
    return dict(train=train,train_raw=train_raw,qraw=qraw,fields=fields,
        train_identity=old_train,exposed_identity=old_exposed,exposed_predictions=pred,
        exposed_eval_raw=exposed[PREFIX+"EVALUATION_ROWS.jsonl"],cache=cache,data=data,
        expanded_train_bytes=expanded,raw_inputs=raws)

def designs(ctx,guard,counts):
    for i,row in enumerate(ctx["train"]):
        guard();old=row["features"]["hcsn"]
        need(type(old) is list and len(old)==24,"TRAIN_OLD24")
        raw=b"".join(json_number_bytes(v) for v in old)+ctx["qraw"][i*192:(i+1)*192]
        identity=ctx["train_identity"][i];sha=hashlib.sha256(raw).hexdigest()
        need(identity["schema"]=="hepta.fixed-field-consumer.train-prediction.v1"
             and identity["index"]==i and identity["row_id"]==row["row_id"]
             and identity["design_sha256"]["hcsn"]==sha,"SAME_TRAIN_DESIGN_BYTES")
        yield dict(kind="train",index=i,row_id=row["row_id"],split="train",design_sha256=sha),raw
        add(counts,"completed_train_designs")
    for flow,row in enumerate(ctx["exposed_predictions"]):
        guard()
        need(row["schema"]=="hepta.representation48.prediction-row.v1"
             and type(row["flow"]) is int and row["flow"]==flow and row["label_access"] is False
             and set(row["designs"])==set(ARMS),"EXPOSED_FLOW_IDENTITY")
        old=row["old_features"]["hcsn"]
        need(type(old) is list and len(old)==24,"EXPOSED_OLD24")
        oldraw=b"".join(hex_number_bytes(v) for v in old)
        identity=ctx["exposed_identity"][flow]
        need(identity["schema"]=="hepta.fixed-field-consumer.exposed-prediction.v1"
             and identity["index"]==identity["flow"]==flow,"BASELINE_FLOW")
        for arm in ARMS:
            q=row["designs"][arm]["q_hex"]
            need(type(q) is list and len(q)==24,"EXPOSED_Q24")
            qr=b"".join(hex_number_bytes(v) for v in q)
            need(all(0<b<0x7ff0000000000000 for b in struct.unpack("<24Q",qr)),
                 "EXPOSED_POSITIVE_Q")
            raw=oldraw+qr;sha=hashlib.sha256(raw).hexdigest()
            need(identity["design_sha256"]["hcsn"][arm]==sha,"SAME_EXPOSED_DESIGN_BYTES")
            yield dict(kind="exposed",flow=flow,arm=arm,design_sha256=sha,already_exposed=True),raw
            add(counts,"completed_exposed_designs")

def exact_design(raw,counts):
    need(type(raw) is bytes and len(raw)==384,"FULL48_F64_DESIGN_BYTES")
    q=tuple(decode_word(b,64) for b in struct.unpack("<48Q",raw))
    add(counts,"design_F64_words_exactly_decoded",48)
    add(counts,"design_sha_equalities")
    return q

"""Fixed two-view functional contract. No model execution or utility optimization."""
import hashlib
import json

from .context_contract import (PROFILE as CONTEXT_PROFILE, CONTEXT_SHA256,
    DATA_MANIFEST_SHA256, TRAIN_SPLIT_SHA256, FRAME_SHA256, CHECKPOINTS,
    DERIVATION, RELATION, required_context_capabilities)

PROFILE = "hepta.shared-capture-functional-joint.v1"
KINDS = ("image", "video")
AXES = ("dense_macs", "neural_calls", "events", "output_bytes")
FUNCTIONAL_ROUNDS = 8
MAXIMUM_OWNER_OPERATIONS = 20
MAXIMUM_RETAINED_BYTES = 4*1024*1024
STAGES = {"image": ("initialize", "readout"),
    "video": ("initialize", "readout", "advance", "readout", "advance", "readout", "advance", "readout")}
NEXT_COST = {"image.initialize": (254464,1,28,0), "image.readout": (58368,1,0,3136),
    "video.initialize": (729088,1,256,0), "video.readout": (229376,1,0,12288),
    "video.advance": (182272,1,64,0)}
FULL_PHYSICAL_COST = (2506240,10,476,52288)
CRASH_PREFIX_COST = (1271296,4,284,15424)
RESUME_SUFFIX_COST = (1234944,6,192,36864)
THREE_MANIFEST_SHA = "b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998"
VIDEO_MANIFEST_SHA = "622c9c8787fee289f9e1d86228947e474b2379ccd627c62b17da8030b6f96407"
IMAGE_CONFIGURATION = {"bytes":1267,"sha256":"15e1ea37abf65fdcc5bbb32b3e5d9a0fcb989b5845bf4f97e950f5932520c6d9"}
RAW_FILES = {"image":"image.derived.u8","video":"video.context.u8"}
PREPARED_FILES = ("ORIGINAL_THREE_INPUT_MANIFEST.json","VIDEO_INPUT_MANIFEST.json",
    "video.pt","video.context.u8","SEALED_SELECTION.json","DATA_MANIFEST.json",
    "image.pt","image.config.json","image.derived.u8","CONTEXT_MANIFEST.json")
MANIFEST_SCHEMA = "hepta.shared-capture-derived-private-inputs.v1"


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def hex64(value):
    return type(value) is str and len(value)==64 and all(x in "0123456789abcdef" for x in value)


def integer(value,low,high,label):
    if type(value) is not int or not low<=value<=high:
        raise ValueError(label)
    return value


def progress(value):
    if type(value) not in (list,tuple) or len(value)!=2:
        raise ValueError("two committed modality coordinates")
    return tuple(integer(x,0,len(STAGES[k]),"bounded actual progress") for k,x in zip(KINDS,value))


def functional_progress(round_index):
    integer(round_index,0,FUNCTIONAL_ROUNDS,"bounded functional round")
    return (min(round_index,2),round_index)


def functional_actions(round_index):
    integer(round_index,0,FUNCTIONAL_ROUNDS-1,"available functional round")
    return tuple(k+"."+STAGES[k][round_index] for k in KINDS if round_index<len(STAGES[k]))


def functional_plan():
    return {"schema":PROFILE,"rounds":[list(functional_actions(i)) for i in range(FUNCTIONAL_ROUNDS)],
        "model_actions":10,"owner_operations":20,"solver":"none","required_modalities":list(KINDS)}


def consumed(value):
    p=progress(value)
    rows=[NEXT_COST[k+"."+a] for k,n in zip(KINDS,p) for a in STAGES[k][:n]]
    return tuple(sum(row[j] for row in rows) for j in range(4))


def remaining(value,limits=FULL_PHYSICAL_COST):
    used=consumed(value)
    if tuple(limits)!=FULL_PHYSICAL_COST:
        raise ValueError("exact declared two-view physical limits")
    return tuple(limit-cost for limit,cost in zip(limits,used))


def phase(kind,index):
    if kind not in KINDS:
        raise ValueError("unavailable shared-capture modality")
    integer(index,0,len(STAGES[kind]),"actual stage index")
    if index==0:return "NEW"
    if index==len(STAGES[kind]):return "TERMINAL"
    return "READOUT_READY" if STAGES[kind][index]=="readout" else "ADVANCE_READY"


def source_record():
    return {"dataset_manifest_sha256":DATA_MANIFEST_SHA256,"train_split_sha256":TRAIN_SPLIT_SHA256,
        "capture":"bear","split":"train","context_frame_indices":[0,1,2,3],
        "frame_rgb32_sha256":list(FRAME_SHA256),"context_u8_sha256":CONTEXT_SHA256,"timestamp_seconds":None}


def metadata_record(image_sha):
    if not hex64(image_sha):raise ValueError("actual prepared image byte identity")
    source=source_record()
    return {"schema":CONTEXT_PROFILE,"source":source,"context_digest":digest(source),
        "relation":RELATION,"required_modalities":list(KINDS),"unavailable_modalities":["text","speech"],
        "image_derivation":dict(DERIVATION),
        "views":{"image":{"bytes":784,"sha256":image_sha,"raw_shape":[1,28,28],
            "input_frame_indices":[3],"output_frame_indices":[3]},
            "video":{"bytes":12288,"sha256":CONTEXT_SHA256,"raw_shape":[1,4,32,32,3],
            "input_frame_indices":[0,1,2,3],"output_frame_indices":[4,5,6,7]}},
        "normalization":"float32(uint8)/255","checkpoint_sha256":dict(CHECKPOINTS),
        "new_training":False,"shared_semantic_alignment_measured":False,
        "source_view_is_out_of_distribution_for_fashion_model":True,
        "dense_model_cost":dict(zip(AXES,FULL_PHYSICAL_COST)),"host_preparation_cost_measured_separately":True}


def validate_metadata(record):
    if type(record) is not dict:
        raise ValueError("shared capture record")
    try:expected=metadata_record(record["views"]["image"]["sha256"])
    except (KeyError,TypeError) as error:
        raise ValueError("shared capture record schema") from error
    if canonical(record)!=canonical(expected):
        raise ValueError("shared context provenance, derived view or output time differs")
    return record


def resource_manifest():
    return {"schema":"hepta.shared-capture-functional-resources.v1","batch":1,
        "units":{"dense_macs":"completed executed dense multiply-accumulates",
            "neural_calls":"image stem/decoder and video stem/head root entries",
            "events":"HCSN stem input batch times time events including video patches",
            "output_bytes":"new logical tensor bytes committed once to durable outbox"},
        "next_action_cost":{k:list(v) for k,v in NEXT_COST.items()},
        "full_cost":dict(zip(AXES,FULL_PHYSICAL_COST)),"rounds":8,"model_actions":10,
        "successful_owner_operations":20,"owner_operation_limit":MAXIMUM_OWNER_OPERATIONS,
        "retained_serialized_byte_limit":MAXIMUM_RETAINED_BYTES,"external_delivery_acknowledged":False,
        "wall_loading_preparation_and_storage_separately_observed":True,
        "reservation_is_not_proof_of_physical_execution":True,
        "excluded_from_dense_macs":["scan","nonlinearities","layout","copies","validation","serialization","I/O","loading"]}


def validate_manifest(value):
    keys={"schema","files","context_record_sha256","context_digest","input_tensor_digests",
        "original_three_manifest_sha256","original_video_manifest_sha256","required_modalities",
        "derived_source_relation","models","is_private","new_training"}
    if type(value) is not dict or set(value)!=keys or value["schema"]!=MANIFEST_SCHEMA:
        raise ValueError("exact shared capture private manifest schema")
    if any(type(value[k]) is not dict for k in ("files","input_tensor_digests","models")):
        raise ValueError("manifest identity mappings")
    required_context_capabilities(value["required_modalities"])
    if (value["original_three_manifest_sha256"]!=THREE_MANIFEST_SHA or
        value["original_video_manifest_sha256"]!=VIDEO_MANIFEST_SHA or
        value["context_digest"]!=digest(source_record()) or value["derived_source_relation"]!=RELATION or
        value["is_private"] is not True or value["new_training"] is not False or
        set(value["files"])!=set(PREPARED_FILES) or set(value["input_tensor_digests"])!=set(KINDS) or
        any(not hex64(x) for x in value["input_tensor_digests"].values())):
        raise ValueError("frozen source/model/view support differs")
    for name,row in value["files"].items():
        if type(row) is not dict or set(row)!={"bytes","sha256"} or not hex64(row["sha256"]):
            raise ValueError("exact private file identity")
        integer(row["bytes"],1,4*1024*1024,"bounded private file")
    for kind,expected in CHECKPOINTS.items():
        if value["models"].get(kind)!=expected or value["files"][kind+".pt"]["sha256"]!=expected:
            raise ValueError("original selected checkpoint identity")
    if set(value["models"])!=set(KINDS) or value["files"]["image.config.json"]!=IMAGE_CONFIGURATION:
        raise ValueError("exact original two decoder configurations")
    if (value["files"]["video.context.u8"]!={"bytes":12288,"sha256":CONTEXT_SHA256} or
        value["files"]["image.derived.u8"]["bytes"]!=784 or
        value["files"]["CONTEXT_MANIFEST.json"]["sha256"]!=value["context_record_sha256"]):
        raise ValueError("actual prepared context/view identity")
    return value

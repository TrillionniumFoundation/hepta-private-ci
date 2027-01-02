"""Source-only exact derived-view contract; no I/O, Torch or dataset creation."""
import hashlib
import json

PROFILE = "hepta.shared-capture-derived-views.v1"
CONTEXT_SHA256 = "5ddd7350ead3fa7a61542d0fef3982920bf966d6368203bff0e90918b286eace"
DATA_MANIFEST_SHA256 = "c2e6505fd848d7282475fd367aa534843ff576d5e7d197dcf3defb1f332bc16d"
TRAIN_SPLIT_SHA256 = "8a74d5b7fdf7e016318fa7cef7764ce74585518e2c170add67174e63e3f487f0"
FRAME_SHA256 = (
    "a6d64c93870980883641d137e0618424d7cd7d9ce2b46db930ff76c79534d1d5",
    "2115505c01ae0d22b67bf31cece7d2fae8d9d8a5ac41060c54ce1576039428d9",
    "9d724c3eccc81a673fc021f675346f353f484c35b9de63f2fe49add87ad48f91",
    "199ca58dce8e7f7a62dd3bcc7084f18e9a17689fb6688520cf55b54467148122",
)
CHECKPOINTS = {
    "image": "d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185",
    "video": "8fb43c8d452c0bab3d494a5ac8151ddbaccea1230fc1a57f171f6bee43b910a6",
}
RELATION = "deterministically_derived_view_of_same_capture"
DERIVATION = {
    "source_frame_index": 3, "crop_rows": [2,30], "crop_columns": [2,30],
    "integer_rgb_weights": [77,150,29], "integer_rounding_offset":128,
    "integer_divisor":256, "output_encoding":"uint8-C-HW",
    "independent_sensor_pair":False, "trained_transform":False,
}
FULL_COST = {"dense_macs":2506240,"neural_calls":10,"events":476,"output_bytes":52288}


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def digest(raw):
    if type(raw) is not bytes:
        raise ValueError("immutable byte payload required")
    return hashlib.sha256(raw).hexdigest()


def required_context_capabilities(required):
    if type(required) not in (tuple,list) or tuple(required)!=("image","video"):
        raise ValueError("required shared context unavailable; only image/video derived views are defined")
    return ("image","video")


def validate_context_bytes(raw):
    if type(raw) is not bytes or len(raw)!=12288 or digest(raw)!=CONTEXT_SHA256:
        raise ValueError("exact already-authorized four-frame RGB32 context required")
    for index,expected in enumerate(FRAME_SHA256):
        if digest(raw[index*3072:(index+1)*3072])!=expected:
            raise ValueError("capture frame identity or order differs from recorded provenance")


def derive_image_view(raw):
    """A future approved prepare may call this; no call was made at source freeze."""
    validate_context_bytes(raw)
    pixels=[]
    for y in range(2,30):
        for x in range(2,30):
            offset=3*3072+3*(32*y+x)
            red,green,blue=raw[offset:offset+3]
            pixels.append((77*red+150*green+29*blue+128)//256)
    result=bytes(pixels)
    if len(result)!=784:
        raise ValueError("fixed center view shape")
    return result


def describe_prepared_context(raw,required=("image","video")):
    """Return actual data identities only when supplied exact original bytes."""
    required_context_capabilities(required)
    image=derive_image_view(raw)
    source={"dataset_manifest_sha256":DATA_MANIFEST_SHA256,
        "train_split_sha256":TRAIN_SPLIT_SHA256,"capture":"bear","split":"train",
        "context_frame_indices":[0,1,2,3],"frame_rgb32_sha256":list(FRAME_SHA256),
        "context_u8_sha256":CONTEXT_SHA256,"timestamp_seconds":None}
    result={"schema":PROFILE,"source":source,"context_digest":digest(canonical(source)),
        "relation":RELATION,"required_modalities":["image","video"],
        "unavailable_modalities":["text","speech"],"image_derivation":dict(DERIVATION),
        "views":{"image":{"bytes":784,"sha256":digest(image),"raw_shape":[1,28,28],
                         "input_frame_indices":[3],"output_frame_indices":[3]},
                 "video":{"bytes":12288,"sha256":digest(raw),"raw_shape":[1,4,32,32,3],
                         "input_frame_indices":[0,1,2,3],"output_frame_indices":[4,5,6,7]}},
        "normalization":"float32(uint8)/255","checkpoint_sha256":dict(CHECKPOINTS),
        "new_training":False,"shared_semantic_alignment_measured":False,
        "source_view_is_out_of_distribution_for_fashion_model":True,
        "dense_model_cost":dict(FULL_COST),"host_preparation_cost_measured_separately":True}
    return image,result


def validate_prepared_context(raw,image,record,required=("image","video")):
    expected_image,expected=describe_prepared_context(raw,required)
    if type(image) is not bytes or image!=expected_image:
        raise ValueError("derived image has a different source frame or pixel transform")
    if type(record) is not dict or canonical(record)!=canonical(expected):
        raise ValueError("shared context provenance, time mapping or modality contract differs")
    return True

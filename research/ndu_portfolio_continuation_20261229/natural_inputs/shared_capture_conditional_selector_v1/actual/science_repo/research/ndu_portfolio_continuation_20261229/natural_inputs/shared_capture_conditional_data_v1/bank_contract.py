"""Fixed same-capture development data and terminal scoring declaration."""
import hashlib
import json
import struct

PROFILE = "hepta.shared-capture-conditional-data.v1"
SPLITS = ("train", "validation", "test")
KINDS = ("image", "video")
AXES = ("dense_macs", "neural_calls", "events", "output_bytes")
BANK_MANIFEST = dict(bytes=2858, sha256="c2e6505fd848d7282475fd367aa534843ff576d5e7d197dcf3defb1f332bc16d")
MODEL_INPUT_MANIFEST = dict(bytes=2427, sha256="65b7b290feb3e7182060a57a49b0410b39447afb961759977a699a8a02ac74b8")
CHECKPOINTS = {"image":"d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185",
    "video":"8fb43c8d452c0bab3d494a5ac8151ddbaccea1230fc1a57f171f6bee43b910a6"}
BANK = json.loads(r'''{
  "files": {
    "test.npz": {
      "bytes": 372130,
      "captures": 6,
      "dtype": "uint8",
      "raw_tensor_sha256": "cd8a139ec514cf19d2fa2015312c16462c8f1215b573712d68eb125a7166b668",
      "sha256": "f2c5f8e4d4d15a21b31ee2bd76e6f81808c92ac9679fae62d0dfbdbad18c72e6",
      "shape": [
        6,
        24,
        32,
        32,
        3
      ],
      "windows": 102
    },
    "train.npz": {
      "bytes": 1302584,
      "captures": 21,
      "dtype": "uint8",
      "raw_tensor_sha256": "fc1f265d36a51a8067b9a91d9d178d9b82d5cf1ca083dd7e7dd72adc485d9540",
      "sha256": "8a74d5b7fdf7e016318fa7cef7764ce74585518e2c170add67174e63e3f487f0",
      "shape": [
        21,
        24,
        32,
        32,
        3
      ],
      "windows": 357
    },
    "validation.npz": {
      "bytes": 443621,
      "captures": 7,
      "dtype": "uint8",
      "raw_tensor_sha256": "d74de4020ba25ff3bd5899f224e62a7980424d4b14b5e856b90cbef7abcae944",
      "sha256": "0ef4394b2e4812ae7a1e3540c4341ba018cbefb013abe3a3ad2262c2dfbd1e37",
      "shape": [
        7,
        24,
        32,
        32,
        3
      ],
      "windows": 119
    }
  },
  "splits": {
    "test": [
      "bmx-trees",
      "car-shadow",
      "dance-twirl",
      "horsejump-high",
      "libby",
      "scooter-black"
    ],
    "train": [
      "bear",
      "bmx-bumps",
      "breakdance-flare",
      "bus",
      "car-turn",
      "elephant",
      "flamingo",
      "hike",
      "kite-walk",
      "lucia",
      "mallard-fly",
      "motorbike",
      "paragliding",
      "rhino",
      "rollerblade",
      "scooter-gray",
      "soccerball",
      "surf",
      "swing",
      "tennis",
      "train"
    ],
    "validation": [
      "blackswan",
      "car-roundabout",
      "cows",
      "dog",
      "kite-surf",
      "paragliding-launch",
      "soapbox"
    ]
  }
}''')
MODEL_ASSET_NAMES = ("INPUT_MANIFEST.json", "ORIGINAL_THREE_INPUT_MANIFEST.json",
    "VIDEO_INPUT_MANIFEST.json", "CONTEXT_MANIFEST.json", "DATA_MANIFEST.json",
    "SEALED_SELECTION.json", "image.pt", "image.config.json", "video.pt")
STAGES = {"image":("initialize","readout"),
    "video":("initialize","readout","advance","readout","advance","readout","advance","readout")}
COSTS = {"image.initialize":(254464,1,28,0), "image.readout":(58368,1,0,3136),
    "video.initialize":(729088,1,256,0), "video.readout":(229376,1,0,12288),
    "video.advance":(182272,1,64,0)}
FULL_COST = (2506240,10,476,52288)
TOTAL_COST = (85212160,340,16184,1777792)
REQUESTS = 34
ROUNDS_PER_REQUEST = 8
OWNER_OPERATIONS_PER_REQUEST = 20
MAXIMUM_RETAINED_BYTES = 4 * 1024 * 1024
TOTAL_OWNER_OPERATIONS = 680

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def hex64(value):
    return type(value) is str and len(value)==64 and all(c in "0123456789abcdef" for c in value)

def requests():
    return tuple(dict(request_id="davis:"+split+":"+capture+":w0000", split=split,
        capture_id=capture, capture_index=index, window_start=0)
        for split in SPLITS for index,capture in enumerate(BANK["splits"][split]))

def source_declaration():
    return dict(schema=PROFILE, source_manifest=BANK_MANIFEST, bank=BANK,
        request_order=list(requests()), window_starts=[0], past_frames=[0,1,2,3],
        future_frames=[4,5,6,7], frame_shape=[32,32,3], frame_encoding="uint8-C-HWC",
        independent_sampling_unit="capture", overlapping_windows_used=False,
        heldout_kind="development_heldout_previously_accessed",
        timestamp_seconds=None, new_downloads=0, text_available=False, speech_available=False)

def score_rule():
    from .return_contract import SCORE_SPEC
    return json.loads(json.dumps(SCORE_SPEC))

def feature_rule():
    from .return_contract import FEATURE_SPEC
    return json.loads(json.dumps(FEATURE_SPEC))

def derive_image(past):
    if type(past) is not bytes or len(past)!=12288:
        raise ValueError("exact four-frame RGB32 past")
    out=[]
    for y in range(2,30):
        for x in range(2,30):
            start=3*3072+3*(32*y+x)
            r,g,b=past[start:start+3]
            out.append((77*r+150*g+29*b+128)//256)
    return bytes(out)

def progress(round_index):
    if type(round_index) is not int or not 0<=round_index<=8:
        raise ValueError("fixed complete trajectory cursor")
    return (min(round_index,2),round_index)

def actions(round_index):
    if type(round_index) is not int or not 0<=round_index<8:
        raise ValueError("fixed next collector round")
    return tuple((kind,STAGES[kind][round_index]) for kind in KINDS if round_index<len(STAGES[kind]))

def used_cost(p):
    if type(p) not in (list,tuple) or len(p)!=2 or any(
            type(v) is not int or not 0<=v<=len(STAGES[k]) for k,v in zip(KINDS,p)):
        raise ValueError("two actual per-member prefixes")
    rows=[COSTS[k+"."+action] for k,n in zip(KINDS,p) for action in STAGES[k][:n]]
    return dict(zip(AXES,(sum(row[j] for row in rows) for j in range(4))))

def remaining(p):
    used=used_cost(p)
    return {axis:limit-used[axis] for axis,limit in zip(AXES,FULL_COST)}

def phase(kind,index):
    if kind not in KINDS or type(index) is not int or not 0<=index<=len(STAGES[kind]):
        raise ValueError("model phase index")
    if index==0:return "NEW"
    if index==len(STAGES[kind]):return "TERMINAL"
    return "READOUT_READY" if STAGES[kind][index]=="readout" else "ADVANCE_READY"

def plan():
    return dict(schema=PROFILE, rounds=[[k+"."+a for k,a in actions(i)] for i in range(8)],
        owner_operations=20, model_actions=10, selector="none_fixed_collection_plan",
        actual_prefixes_only=True, alternate_interleavings_not_observed=True,
        four_modal_semantic_or_ndu_optimality_claim=False)

def integer(value, low, high, label):
    if type(value) is not int or not low<=value<=high:
        raise ValueError(label)
    return value

def validate_progress(value):
    if type(value) not in (tuple,list) or len(value)!=2:
        raise ValueError("two actual model progress coordinates")
    return tuple(integer(n,0,len(STAGES[k]),"model progress") for k,n in zip(KINDS,value))

def action_names(round_index):
    return tuple(k+"."+a for k,a in actions(round_index))

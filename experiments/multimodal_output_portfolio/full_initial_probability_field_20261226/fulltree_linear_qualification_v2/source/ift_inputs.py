"""Pinned saved N2 arrays; the 42 leaf G/M array values are not decoded."""
import base64
import hashlib
from pathlib import Path
import zipfile
import numpy as np
import natural400_media as media
import memory_codec as memory
from natural400_kernel import FrozenInnovationKernel
from natural400_common import checked,owned
from outer_support import record
from n4_return_pack import parse_json
import ift_parameters as p

OWNER="d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3"
NPZ={"bytes":6668430,"sha256":"baa9d39123bdfe3616d48a790cefd90408bba1343005a648997f5ec976c68fff"}
BINDING={"bytes":1708666,"sha256":"2c7f22109ae534fe1407e57e786e470995fbb4ca643889460927d65ea4fec2e1"}
INITIAL={"bytes":47998836,"sha256":"657e71d3be95ae95dbec20fd907cc2c9df7c37758dba10dc20ce2a7c004610eb"}
INITIAL_RESULT={"bytes":11503,"sha256":"4463ee5e5ba2ae41f3eaf7e631db29e6cd10afe42b0bf0f02a3e328cab30fa76"}
COMPACT_MEMBERS=p.ORIGINAL_NAMES+("kernel_weight","kernel_bias","embedding","missing")
LEAF_NAMES=tuple(name+"_%02d"%j for j in range(21) for name in ("gross","moment"))
ADDED_MEMBERS=tuple("input_"+k.removeprefix("initial_") for k in p.ADDED)

def bound(path,pin):
    path=Path(path)
    if not path.is_absolute() or path.resolve()!=path or any(x.is_symlink() for x in (path,*path.parents)):
        raise ValueError("Canonical nonsymlink retained input")
    if record(path)!=pin:raise ValueError("Pinned saved input differs: "+str(path))
    return path

def load(inputs,retain):
    if type(inputs) is not dict or set(inputs)!={"compact_npz","compact_binding","initial_npz","initial_result"}:
        raise ValueError("Exactly four fixed saved input paths")
    pins={"compact_npz":NPZ,"compact_binding":BINDING,"initial_npz":INITIAL,"initial_result":INITIAL_RESULT}
    paths={key:bound(inputs[key],pin) for key,pin in pins.items()}
    raw=paths["compact_binding"].read_bytes()
    retain("compact_binding_raw",{"raw":raw,"descriptor":BINDING})
    binding=parse_json(raw)
    if (binding.get("schema")!="ndu.native-c0.compact-N2-input.v1"
        or binding.get("npz")!=NPZ or binding.get("owner_identity")!=OWNER
        or binding.get("parameter_words")!=825327
        or binding.get("parameter_names")!=list(p.ORIGINAL_NAMES)
        or len(binding.get("packets",[]))!=2
        or binding.get("new_model_target_or_eval_calls")!=0):
        raise ValueError("Executed compact train-only input schema")
    if set(binding["arrays"])!=set(COMPACT_MEMBERS)|set(LEAF_NAMES):
        raise ValueError("Original 63-member declaration")
    actual={}
    with zipfile.ZipFile(paths["compact_npz"]) as archive:
        names=archive.namelist()
        if len(names)!=63 or len(set(names))!=63 or set(names)!={k+".npy" for k in binding["arrays"]}:
            raise ValueError("Exact original NPZ central-directory membership")
    with np.load(paths["compact_npz"],allow_pickle=False) as archive:
        for name in COMPACT_MEMBERS:
            value=archive[name]
            retain("compact_array_"+name,value)
            pin=binding["arrays"][name]
            if value.dtype.str!=pin["dtype"] or list(value.shape)!=pin["shape"] or value.nbytes!=pin["bytes"]:
                raise ValueError("Declared original array words: "+name)
            shape=p.SHAPES[name] if name in p.ORIGINAL_NAMES else {
                "kernel_weight":(15,2),"kernel_bias":(2,),
                "embedding":(2,4,768),"missing":(2,4)}[name]
            actual[name]=owned(checked(value,shape,name))
    original={k:actual[k] for k in p.ORIGINAL_NAMES}
    old=p.original_owner(original)
    if (old.identity!=OWNER or old.input_weights.identity!=binding["input_owner_identity"]
        or old.head_owner.identity!=binding["head_owner_identity"]):
        raise ValueError("Original seventeen-block owner identity differs")
    kernel=FrozenInnovationKernel(actual["kernel_weight"],actual["kernel_bias"])
    if kernel.source_id!=binding["kernel_source"]:raise ValueError("Original kernel identity")
    packets=[]
    for row in binding["packets"]:
        if set(row)!={"identity","memories"} or len(row["memories"])!=4:
            raise ValueError("Four exact retained observed memories")
        memories=[]
        for mode,item in enumerate(row["memories"]):
            if (set(item)!={"mode","raw_base64","values","missing","sha256"}
                or item["mode"]!=mode or type(item["values"]) is not list
                or type(item["missing"]) is not list):
                raise ValueError("Exact compact Memory schema")
            payload=base64.b64decode(item["raw_base64"],validate=True)
            if hashlib.sha256(payload).hexdigest()!=item["sha256"]:
                raise ValueError("Original observed payload hash")
            memories.append(memory.Memory(mode,payload,tuple(item["values"]),
                                          tuple(item["missing"]),item["sha256"]))
        packet=media.ObservedPacket(tuple(memories),row["identity"])
        media.validate_packet(packet);packets.append(packet)
    missing=np.stack([media.missing_fraction(packet) for packet in packets])
    if missing.tobytes()!=actual["missing"].tobytes():
        raise ValueError("Stored missing fractions differ from the actual packets")
    raw=paths["initial_result"].read_bytes()
    retain("initial19_result_raw",{"raw":raw,"descriptor":INITIAL_RESULT})
    result=parse_json(raw)
    if (result.get("status")!="PASSED" or result.get("schema")!="hepta.initial-law.numerical-qualification.v1"
        or result.get("source_manifest_sha256")!="8bd7658deb40db380ec556b19cb0a2f20e593d5bc8e1374a539cc9207cc25b50"
        or result.get("rows")!=2 or result.get("augmentation_parameters")!=1230808
        or result.get("words")!={**INITIAL,"arrays":77,"file":"NUMERICAL_WORDS.original.npz"}):
        raise ValueError("Original nineteen-check augmentation source")
    words=dict(original)
    with np.load(paths["initial_npz"],allow_pickle=False) as archive:
        if len(archive.files)!=77 or not set(ADDED_MEMBERS).issubset(archive.files):
            raise ValueError("Original augmentation archive membership")
        for name,member in zip(p.ADDED,ADDED_MEMBERS):
            value=archive[member]
            retain("initial19_array_"+name,value)
            words[name]=owned(checked(value,p.SHAPES[name],name))
    p.admit_words(words)
    for key,pin in pins.items():
        if record(paths[key])!=pin:raise ValueError("Retained input changed during projection")
    return {"words":words,"embedding":actual["embedding"],"missing":actual["missing"],
        "packets":tuple(packets),"kernel":kernel,"original_owner":old,
        "provenance":{"compact_npz":NPZ,"compact_binding":BINDING,
            "initial19_npz":INITIAL,"initial19_result":INITIAL_RESULT,
            "original_owner":OWNER,"rows":2,"selected_compact_array_names":COMPACT_MEMBERS,
            "decoded_leaf_GM_array_names":(),"initial19_array_names":ADDED_MEMBERS,
            "old_tree_resealed_or_replayed":False,"new_codec_or_bank_calls":0,
            "original_raw_file_hash_reads_include_opaque_unselected_members":True,
            "new_initial_profile_combines_two_separately_retained_sources":True}}

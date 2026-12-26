"""Only two previously retained training rows and three qualified Walsh blocks."""
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile
import numpy as np
import ntrain_parameters as old
import walsh_tree_parameters as parameters
import initial_walsh_field as initial
import natural400_media as media
import memory_codec as memory
from natural400_kernel import FrozenInnovationKernel
from natural400_common import owned
from integration_io import read_bound,write
from integration_inputs import paths

C0_ROOT="/home/qian-qi/work/ndu-native-c0-real-tree-integration-29c21622-20261226-v2"
WALSH_ROOT="/home/qian-qi/work/ndu-walsh-initial-qualification-29c21622-20261226-v1"
OWNER="d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3"
INPUTS={
 "compact_binding":{"path":C0_ROOT+"/first_qualification_q1/science/N2_INPUT_BINDING.json",
  "bytes":1708666,"sha256":"2c7f22109ae534fe1407e57e786e470995fbb4ca643889460927d65ea4fec2e1"},
 "compact_words":{"path":C0_ROOT+"/first_qualification_q1/science/N2_INPUT_WORDS.npz",
  "bytes":6668430,"sha256":"baa9d39123bdfe3616d48a790cefd90408bba1343005a648997f5ec976c68fff"},
 "walsh_words":{"path":WALSH_ROOT+"/first_qualification_q1/science/numerical/NUMERICAL_WORDS.original.npz",
  "bytes":5515964,"sha256":"7feb6da80fb6c8a013c3eba32c601518152fc941793e97860819b360b59c53e2"}}
WALSH_ARRAYS={key:"fwd_002_input_"+key for key in ("gain","bias","mix")}

def _array(value,shape,label):
    if (type(value) is not np.ndarray or value.dtype.str!="<f8"
        or value.shape!=shape or value.dtype.hasobject or not np.isfinite(value).all()):
        raise ValueError("Exact finite retained F64 layout: "+label)
    return owned(value)

def _zip(raw,*,members,uncompressed_cap):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info=z.infolist()
        if len(info)!=members or len({i.filename for i in info})!=members:
            raise ValueError("Exact saved NPZ member count")
        total=0
        for i in info:
            if (not i.filename.endswith(".npy") or "/" in i.filename or "\\" in i.filename
                or i.is_dir() or i.flag_bits&1 or i.compress_type not in (0,8)
                or i.file_size>16<<20):
                raise ValueError("Bounded canonical numeric ZIP member")
            total+=i.file_size
        if total>uncompressed_cap:raise ValueError("Saved NPZ expansion cap")
        return tuple(i.filename[:-4] for i in info)

def load(binding,output,retain):
    if type(binding) is not dict or binding.get("schema")!="ndu.walsh-tree.retained-input.v1":
        raise ValueError("Frozen compact input profile")
    if binding.get("inputs")!=INPUTS or binding.get("walsh_arrays")!=WALSH_ARRAYS:
        raise ValueError("Exact original files and fwd_002 array names")
    if binding.get("original_owner")!=OWNER or binding.get("row_indices")!=[0,1]:
        raise ValueError("Same admitted two training rows")
    raw={}
    for label,row in INPUTS.items():
        request={"operation":"original_input_read","phase":"request","label":label,**row}
        retain(request)
        value=read_bound(Path(row["path"]),{k:row[k] for k in ("bytes","sha256")},cap=16<<20)
        saved=write(Path(output)/"input_originals"/(label+(".json" if label=="compact_binding" else ".npz")),value)
        retain({"operation":"original_input_read","phase":"returned","label":label,
                "raw":value,"saved":saved,"original":row})
        raw[label]=value
    meta=json.loads(raw["compact_binding"])
    if (meta["schema"]!="ndu.native-c0.compact-N2-input.v1"
        or meta["owner_identity"]!=OWNER or meta["parameter_words"]!=825327
        or meta["parameter_names"]!=list(old.NAMES)
        or meta["new_model_target_or_eval_calls"]!=0
        or meta["provenance"]["selected_rows"]!=[0,1]
        or meta["provenance"]["source_role_train_only"] is not True
        or meta["provenance"]["eval_paths_opened"]!=0):
        raise ValueError("Original compact source/owner/training scope")
    if meta["npz"]!={k:INPUTS["compact_words"][k] for k in ("bytes","sha256")}:
        raise ValueError("Compact JSON binds this entire NPZ")
    expected=dict(old.shapes(),kernel_weight=(15,2),kernel_bias=(2,),
                  embedding=(2,4,768),missing=(2,4))
    expected.update(("gross_%02d"%j,(2,)) for j in range(21))
    expected.update(("moment_%02d"%j,(2,)) for j in range(21))
    names=_zip(raw["compact_words"],members=63,uncompressed_cap=10<<20)
    if set(names)!=set(expected) or set(meta["arrays"])!=set(expected):
        raise ValueError("Exact63 retained array names")
    arrays={}
    with np.load(io.BytesIO(raw["compact_words"]),allow_pickle=False,max_header_size=1024) as z:
        for name,shape in expected.items():
            a=_array(z[name],shape,name)
            if meta["arrays"][name]!={"dtype":"<f8","shape":list(shape),"bytes":a.nbytes}:
                raise ValueError("Compact shape/byte binding")
            arrays[name]=a
    original={name:arrays[name] for name in old.NAMES}
    original_owner=old.make_owner(original)
    if (original_owner.identity!=OWNER
        or original_owner.input_weights.identity!=meta["input_owner_identity"]
        or original_owner.head_owner.identity!=meta["head_owner_identity"]):
        raise ValueError("Original owner seals differ")
    kernel=FrozenInnovationKernel(arrays["kernel_weight"],arrays["kernel_bias"])
    if kernel.source_id!=meta["kernel_source"]:raise ValueError("Original frozen kernel")
    packets=[]
    if type(meta["packets"]) is not list or len(meta["packets"])!=2:
        raise ValueError("Exactly two original observed packets")
    for p in meta["packets"]:
        memories=[]
        for m in p["memories"]:
            value=base64.b64decode(m["raw_base64"],validate=True)
            memories.append(memory.Memory(m["mode"],value,tuple(m["values"]),
                                          tuple(m["missing"]),m["sha256"]))
        packet=media.ObservedPacket(tuple(memories),p["identity"])
        media.validate_packet(packet);packets.append(packet)
    packets=tuple(packets)
    missing=np.stack([media.missing_fraction(p) for p in packets])
    if missing.dtype!=arrays["missing"].dtype or missing.tobytes()!=arrays["missing"].tobytes():
        raise ValueError("Unchanged input-only missing mask/fraction")
    if meta["paths"]!=json.loads(json.dumps(paths())):
        raise ValueError("Exact21 path ordering")
    gross={p:arrays["gross_%02d"%j] for j,p in enumerate(paths())}
    moments={p:arrays["moment_%02d"%j] for j,p in enumerate(paths())}
    for p in paths():
        if np.any(gross[p]<0) or np.any(gross[p]>1) or np.any(moments[p]<=0):
            raise ValueError("Original bounded leaf quality and positive moment")
    saved_names=_zip(raw["walsh_words"],members=1178,uncompressed_cap=32<<20)
    if not set(WALSH_ARRAYS.values())<=set(saved_names):
        raise ValueError("The original second forward trainable-base inputs are required")
    first={}
    with np.load(io.BytesIO(raw["walsh_words"]),allow_pickle=False,max_header_size=1024) as z:
        for key,name in WALSH_ARRAYS.items():
            first[key]=_array(z[name],initial.SHAPES[key],name)
    initial.make_owner(first["gain"],first["bias"],first["mix"],mode="trainable_mixture")
    if np.any(first["mix"]<=0) or np.any(first["mix"]>=1):
        raise ValueError("This first integrated matrix uses the saved strict-interior mixture")
    values=dict(original,**{"initial_"+key:value for key,value in first.items()})
    owner=parameters.make_owner(values)
    records={name:{"dtype":a.dtype.str,"shape":a.shape,"bytes":a.nbytes,
                   "sha256":hashlib.sha256(a.tobytes(order="C")).hexdigest()}
             for name,a in arrays.items()}
    records.update(("initial_"+k,{"dtype":a.dtype.str,"shape":a.shape,"bytes":a.nbytes,
                    "sha256":hashlib.sha256(a.tobytes(order="C")).hexdigest()}) for k,a in first.items())
    return {"owner":owner,"original_owner":original_owner,"kernel":kernel,
            "embedding":arrays["embedding"],"missing":arrays["missing"],"packets":packets,
            "gross":gross,"moments":moments,"original_words":records,
            "provenance":{"inputs":INPUTS,"source":meta["provenance"],
               "original_owner":OWNER,"walsh_array_names":WALSH_ARRAYS,
               "new_old_model_or_initializer_replayed":0,"new_target_or_eval_reads":0,
               "compact_arrays_decoded":63,"walsh_arrays_decoded":3,
               "walsh_other_arrays_read_as_integrity_bytes_only":1175}}

"""Only selected archive members may be decoded; validation waits for saved policy."""
import hashlib
import io
import json
import zipfile
import torch
from .config import SPLITS

def member(archive,name,evidence,cap):
    if name not in {"manifest.json","UPSTREAM_README.md","ATTRIBUTION.md",
                    "train.rgb8","validation.rgb8"}:
        raise ValueError("test and unknown member decompression prohibited")
    evidence.checkpoint()
    size=archive.getinfo(name).file_size
    row={"member":name,"started":True,"complete":False,"declared_bytes":size}
    evidence.archive_reads.append(row)
    if size>cap or evidence.archive_decoded_bytes+size>1048576:
        raise ValueError("selected archive decompression cap")
    raw=archive.read(name);evidence.archive_decoded_bytes+=len(raw)
    row.update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),complete=True)
    if len(raw)!=size:raise ValueError("selected member short read")
    return raw

def load_manifest(evidence,binding):
    item=binding["private_inputs"][0]
    raw=evidence.read(item["destination"],{k:item[k] for k in ("bytes","sha256")})
    # This whole ZIP identity includes compressed test bytes, never test tensors.
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names=archive.namelist()
        evidence.require(len(names)==6 and set(names)=={"manifest.json","UPSTREAM_README.md",
            "ATTRIBUTION.md","train.rgb8","validation.rgb8","test.rgb8"},"fixed ZIP directory")
        manifest=json.loads(member(archive,"manifest.json",evidence,200000))
        evidence.require(manifest==binding["manifest"],"exact parent manifest")
        for name,digest in (("UPSTREAM_README.md",manifest["publisher_readme_sha256"]),
                            ("ATTRIBUTION.md",manifest["attribution_sha256"])):
            value=member(archive,name,evidence,16384)
            evidence.require(hashlib.sha256(value).hexdigest()==digest,"attribution:"+name)
    return raw,manifest

def load_split(raw,manifest,split,evidence,policy_saved):
    if split not in SPLITS or (split=="validation" and not policy_saved):
        raise ValueError("only train then frozen-policy validation")
    captures=list(SPLITS[split]);r=manifest["splits"][split];name=split+".rgb8"
    expected=r["files"][name]
    evidence.require(r["captures"]==captures and r["windows_per_capture"]==17
        and r["shape"]==[len(captures),24,32,32,3],"fixed shape:"+split)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        evidence.require(archive.getinfo(name).file_size==expected["bytes"],"member size:"+split)
        value=member(archive,name,evidence,expected["bytes"])
    evidence.require(len(value)==expected["bytes"]
        and hashlib.sha256(value).hexdigest()==expected["sha256"],"payload pin:"+split)
    evidence.require(len(r["records"])==len(captures)*24,"frame count:"+split)
    for index,item in enumerate(r["records"]):
        capture,frame=captures[index//24],index%24
        evidence.require(item["capture"]==capture and item["frame_index"]==frame
            and item["source_member"]=="DAVIS/JPEGImages/480p/"+capture+"/"+"%05d.jpg"%frame
            and hashlib.sha256(value[index*3072:(index+1)*3072]).hexdigest()==item["decoded_rgb8_sha256"],
            "frame pin:"+split+":"+str(index))
    frames=torch.frombuffer(bytearray(value),dtype=torch.uint8).reshape(len(captures),24,32,32,3)
    frames=frames.permute(0,1,4,2,3).float().div(255)
    windows=torch.stack([frames[c,s:s+8] for c in range(len(captures)) for s in range(17)])
    return windows[:,:4],windows[:,4:],torch.arange(len(captures)).repeat_interleave(17)

"""A final logical inventory includes its own manifest in the declared byte/count cap."""
import json
from pathlib import Path
from .tq_contract import MAX_FILES,MAX_RETAINED_ARTIFACT_BYTES
from .tq_seal import inventory
from .tq_io import write,read,identity

def finish(root):
    root=Path(root);files=inventory(root)
    result=dict(schema="hepta.copy-three-artifact-manifest.v1",files=files,
        includes_private_originals=True,scope="logical regular files, not filesystem allocation",
        file_count_including_this_manifest=len(files)+1,total_bytes_including_this_manifest=0,
        manifest_bytes=0,individual_file_cap=4194304,
        total_byte_cap=MAX_RETAINED_ARTIFACT_BYTES,file_cap=MAX_FILES)
    previous=None
    for _ in range(16):
        raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        pair=(len(raw),sum(p["bytes"] for p in files.values())+len(raw))
        if pair==previous:break
        result["manifest_bytes"],result["total_bytes_including_this_manifest"]=pair;previous=pair
    else:raise ValueError("bounded final manifest size fixed point")
    if (len(files)+1>MAX_FILES or pair[1]>MAX_RETAINED_ARTIFACT_BYTES or len(raw)>4194304):
        raise ValueError("final manifest is included in every artifact cap")
    pin=write(root/"FINAL_ARTIFACT_MANIFEST.json",result)
    if pin["bytes"]!=result["manifest_bytes"]:raise ValueError("manifest byte count")
    for name,pin0 in files.items():read(root/name,pin0,maximum=4194304,empty=True)
    return pin

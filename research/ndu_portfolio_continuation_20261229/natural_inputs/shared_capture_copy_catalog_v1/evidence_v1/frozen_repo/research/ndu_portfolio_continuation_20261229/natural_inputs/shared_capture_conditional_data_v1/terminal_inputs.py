"""Evaluator-only target reader; constructed only after a complete collection seal."""
import copy
from pathlib import Path

from . import bank_contract as contract
from .bank_io import decoded,identity,read_exact,verify_after
from .policy_inputs import COMMON_KEYS,validate_common,validate_file_map

class TerminalInputs:
    def __init__(self,root,manifest_sha256,source_freeze_sha256,policy_manifest_sha256):
        self.root=Path(root).resolve();self.observed={};self.read_log=[]
        raw=read_exact(self.root/"SCORER_MANIFEST.json",observed=self.observed)
        self.manifest_identity=identity(raw)
        if self.manifest_identity["sha256"]!=manifest_sha256:raise ValueError("external terminal input pin")
        m=decoded(raw)
        if (set(m)!=COMMON_KEYS|{"schema","files","policy_manifest_sha256",
                "may_read_future_only_after_complete_collection_seal"}
                or m["schema"]!="hepta.shared-conditional-terminal-inputs.v1"
                or m["policy_manifest_sha256"]!=policy_manifest_sha256
                or m["may_read_future_only_after_complete_collection_seal"] is not True):
            raise ValueError("isolated terminal input contract")
        rows=validate_common(m,source_freeze_sha256,terminal=True)
        validate_file_map(m["files"],("FUTURE","IMAGE"))
        if set(p.name for p in self.root.iterdir())!=set(m["files"])|{"SCORER_MANIFEST.json"}:
            raise ValueError("exact terminal target whitelist")
        self.manifest=m;self.rows={r["request_id"]:r for r in rows}

    def request(self,request_id):
        if request_id not in self.rows:raise ValueError("fixed terminal capture")
        return copy.deepcopy(self.rows[request_id])

    def targets(self,request_id):
        row=self.request(request_id);result={}
        for label,width,key in (("IMAGE",784,"image_sha256"),("FUTURE",12288,"future_sha256")):
            name=label+"."+row["split"]+".u8"
            raw=read_exact(self.root/name,self.manifest["files"][name],observed=self.observed)
            start=row["capture_index"]*width;selected=raw[start:start+width]
            if identity(selected)["sha256"]!=row[key]:raise ValueError("exact same-capture terminal slice")
            if label=="FUTURE" and [identity(selected[t*3072:(t+1)*3072])["sha256"] for t in range(4)]!=row["future_frame_sha256"]:
                raise ValueError("same-capture future frame order")
            result[label]=selected
            self.read_log.append(dict(request_id=request_id,file=name,verified_container_bytes=len(raw),
                returned_bytes=len(selected),returned_sha256=row[key],terminal_only=True))
        return result

    def verify_unchanged(self):return verify_after(self.observed)

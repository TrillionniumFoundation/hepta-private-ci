#!/usr/bin/env python3
"""Check a count-only projection. No files from the checkpoint are required or opened."""
from pathlib import Path
import hashlib,json
P=Path(__file__).resolve().parent
def need(ok,reason):
    if not ok:raise ValueError(reason)
def sha(data):return hashlib.sha256(data).hexdigest()
def run():
    expected="56b4c9cc182849500b21004df0499fe98f4ae0d7a0a9b241599481d7840620ad"
    raw=(P/"counts.json").read_bytes()
    need(sha(raw)==expected,"saved raw bytes")
    counts=json.loads(raw)
    need(len(counts)==22 and all(type(n)is int and n>=0 for n in counts.values()),"integer counts only")
    host=(P/"projection.log").read_bytes()
    receipt=json.loads((P/"references.json").read_bytes())
    need(receipt["runner"]=={"state":"succeeded","exit_code":0,"stdout_bytes":len(host),
                            "stderr_bytes":0},"runner receipt")
    need(host.decode()=="exit 0 clean True\ncounts "+json.dumps(counts,sort_keys=True)+
         "\ncount sha "+expected+"\n","summary binding")
    need(receipt["tree"]=="538f5baf08762f5d5a1ca34b44334ee6a2001b1b" and
         receipt["commit"]=="0992ec708fa08ade6a2128e21262f88a0f714e35" and
         receipt["reader"]=="40b54a25b0c7c3746ddc79162fd0c24ce628c8067a9f866e3461bea8cfe869d8" and
         receipt["reader.rs"]=="57df90448c1dc254d383bc46ea373320dfadccf3466364703ba43200041f7eff",
         "native reference")
    need(counts["names"]==counts["dtype_f32"]==counts["axes"]==counts["digest_matches"]==208,
         "all tensors")
    need(counts["direct"]==counts["resident_files"]==counts["files"]==counts["independent_file_pins"]==12,
         "all files")
    need(counts["resident_closures"]==1 and counts["local_processes"]==2 and
         counts["source_files_stable"]==209 and counts["scratch_directories_removed"]==1,"lifecycle")
    need(counts["copied_bytes"]==4*counts["f32_elements"]==403296368 and
         counts["resident_bytes"]==counts["container_bytes"]==counts["copied_bytes"]+18560,"bytes")
    need(counts["chunk_references"]==counts["unique_chunks"]==108 and
         counts["segmented_tensors"]==96 and counts["f32_scalar_checks"]==2*208+2*96==608,
         "chunk and boundary counts")
    need(counts["contract_bytes"]==7446 and counts["model_manifest_bytes"]==9302,"encoding lengths")
    print("OK count projection only. Native tensor verification requires the original on-site inputs.")
if __name__=="__main__":run()

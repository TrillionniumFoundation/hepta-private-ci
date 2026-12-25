"""Admitted fixed-stage dispatcher. Direct/BP never load each other's output."""
import json
import os
from pathlib import Path
import resource
import sys
import matched_io as io


def main(path,protocol_sha,stage,out):
    protocol,_=io.protocol_binding(path,protocol_sha,require_review=True)
    io.need(stage in ("direct","bp","verify"),"frozen stage")
    root=Path(protocol["output"]).resolve();out=out.resolve()
    io.need(out==root/stage and out.is_dir(),"fixed stage output")
    claim=json.loads((root/"CLAIM.json").read_bytes())
    stage_claim=json.loads((out/"STAGE_CLAIM.json").read_bytes())
    io.need(claim["key"]==stage_claim["key"]==protocol["scientific_key"]
            and claim["protocol_sha256"]==stage_claim["protocol_sha256"]==protocol_sha
            and stage_claim["stage"]==stage and claim["automatic_retry"] is False
            and claim["source_pins"]==protocol["source_pins"] and claim["input_pins"]==protocol["raw_input_pins"],
            "exclusive reviewed root and stage claims")
    limits=protocol["resources"][stage]
    io.need(resource.getrlimit(resource.RLIMIT_CPU)==(limits["cpu_soft_seconds"],limits["cpu_hard_seconds"])
            and resource.getrlimit(resource.RLIMIT_AS)==(limits["memory_bytes"],limits["memory_bytes"])
            and os.sched_getaffinity(0)=={protocol["CPU_affinity"]}
            and os.getpriority(os.PRIO_PROCESS,0)>=15,"actual resource envelope")
    if stage=="verify":
        import verify_worker
        verify_worker.run(protocol,out,protocol_sha)
    else:
        import arm_worker
        arm_worker.run(protocol,stage,out,protocol_sha)


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),sys.argv[2],sys.argv[3],Path(sys.argv[4]))

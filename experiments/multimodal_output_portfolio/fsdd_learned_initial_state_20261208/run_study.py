"""Run one sealed local phase. Each complete predecessor is read from its original directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback


def sha(p):
    with p.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(p,record):
    with p.open("x") as stream:
        json.dump(record,stream,sort_keys=True,indent=2,allow_nan=False)
        stream.write("\n");stream.flush();os.fsync(stream.fileno())


def main(args):
    pin=sha(args.protocol)
    if pin!=args.protocol_sha256:
        raise ValueError("Original scientific protocol")
    protocol=json.loads(args.protocol.read_bytes())
    source=Path(__file__).resolve().parent
    if not all(sha(source/name)==digest for name,digest in protocol["sources"].items()):
        raise ValueError("Different implementation")
    if sha(args.workspace/"DATA/DATA_V2.json")!=protocol["data_manifest_sha256"]:
        raise ValueError("Different data")
    name=args.mode.upper() if args.mode!="cache" else f"CACHE-{args.shard}"
    if (args.mode=="cache") != (args.shard is not None):
        raise ValueError("Unregistered phase selector")
    out=args.workspace/name;out.mkdir(exist_ok=False)
    start=time.monotonic()
    write(out/"CLAIM.json",{"phase":name,"protocol_sha256":pin,"source_sha256":sha(Path(__file__))})
    try:
        if args.mode=="templates":
            from speech_features import materialize
            materialize(args.workspace/"DATA",out,protocol["data_manifest_sha256"])
            info=json.loads((out/"COMPLETE.json").read_bytes())
        else:
            import torch
            torch.set_num_threads(1);torch.set_num_interop_threads(1)
            torch.use_deterministic_algorithms(True)
            if args.mode=="cache":
                from native_code_bank import extraction
                info=extraction(args,out,protocol)
            else:
                from fit_code_mixture import fit_and_deliver
                info=fit_and_deliver(args,out,protocol)
            info["wall_seconds_before_inventory"]=time.monotonic()-start
            info["protocol_sha256"]=pin
            write(out/"COMPLETE.json",info)
        names=[f for f in sorted(out.rglob("*")) if f.is_file()]
        index=[{"path":p.relative_to(out).as_posix(),"bytes":p.stat().st_size,"sha256":sha(p)} for p in names]
        write(out/"ALL_FILES.json",{"files":index,"excludes_only_itself":True})
        print(json.dumps({"phase":name,"complete_sha256":sha(out/"COMPLETE.json"),"raw_index_sha256":sha(out/"ALL_FILES.json"),
                          "files":len(index)+1,"timed_seconds":time.monotonic()-start},sort_keys=True))
    except BaseException as e:
        write(out/"FAILED.json",{"phase":name,"error":str(e),"type":type(e).__name__,"traceback":traceback.format_exc(),
                                 "elapsed":time.monotonic()-start,"partial_completed_files_preserved":True})
        raise


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("templates","cache","fit"))
    parser.add_argument("--shard",type=int,choices=range(4))
    parser.add_argument("--workspace",type=Path,required=True)
    parser.add_argument("--prior",type=Path,required=True)
    parser.add_argument("--protocol",type=Path,required=True)
    parser.add_argument("--protocol-sha256",required=True)
    main(parser.parse_args())

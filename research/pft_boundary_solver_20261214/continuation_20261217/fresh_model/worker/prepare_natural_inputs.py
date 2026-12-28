"""Prepare natural inputs without loading a language model or observing predictions."""
import argparse
import hashlib
import json
import pathlib
import re
import time
import numpy as np
from natural_protocol import CONTEXT, COUNTS, PARTITIONS, PINS, PROFILE, PROTOCOL_GIT_BLOB

def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as handle:
        for chunk in iter(lambda:handle.read(1<<20),b""):
            h.update(chunk)
    return h.hexdigest()

def checked_bytes(path,key):
    raw=pathlib.Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PINS[key]:
        raise ValueError("input pin mismatch: "+key)
    return raw

def body_bytes(raw):
    text=raw.decode("utf-8",errors="strict")
    starts=list(re.finditer(r"(?m)^\*\*\* START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK[^\r\n]*\*\*\*\s*\r?$",text))
    ends=list(re.finditer(r"(?m)^\*\*\* END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK[^\r\n]*\*\*\*\s*\r?$",text))
    if len(starts)!=1 or len(ends)!=1 or starts[0].end()>=ends[0].start():
        raise ValueError("expected one ordered Gutenberg START/END wrapper pair")
    return text[starts[0].end():ends[0].start()].encode("utf-8")

def sample_positions(start,end,count):
    first,last=start+CONTEXT,end-1
    if count<2 or last-first+1<count:
        raise ValueError("insufficient partition length")
    positions=np.asarray([first+j*(last-first)//(count-1) for j in range(count)],dtype="<i8")
    if len(set(map(int,positions)))!=count:
        raise ValueError("duplicate positions")
    return positions

def create_json(path,value):
    with open(path,"x",encoding="utf-8") as handle:
        json.dump(value,handle,sort_keys=True,indent=2,allow_nan=False)
        handle.write("\n")

def prepare(args):
    import tokenizers
    from tokenizers import Tokenizer
    if tokenizers.__version__!="0.22.2":
        raise ValueError("tokenizer version mismatch")
    started=time.perf_counter()
    out=pathlib.Path(args.out)
    out.mkdir(parents=True,exist_ok=False)
    checked_bytes(args.tokenizer,"tokenizer.json")
    tokenizer=Tokenizer.from_file(args.tokenizer)
    tokenizer.no_padding()
    tokenizer.no_truncation()
    manifest={"profile":PROFILE,"protocol_blob":PROTOCOL_GIT_BLOB,
      "tokenizers_version":tokenizers.__version__,"tokenizer_sha256":sha(args.tokenizer),
      "source_sha256":sha(__file__),"constants_sha256":sha(pathlib.Path(__file__).with_name("natural_protocol.py")),
      "books":{},"splits":{},"no_model_loaded":True}
    seen={}
    for role,key,path in (("adaptation","frankenstein.txt",args.frankenstein),
                          ("protection","time_machine.txt",args.time_machine)):
        raw=checked_bytes(path,key)
        body=body_bytes(raw)
        ids=np.asarray(tokenizer.encode(body.decode("utf-8"),add_special_tokens=False).ids,dtype="<i8")
        if ids.ndim!=1 or not len(ids) or (ids<0).any():
            raise ValueError("invalid corpus token IDs")
        length=len(ids)
        cuts=(0,3*length//5,4*length//5,length)
        manifest["books"][role]={"raw_sha256":hashlib.sha256(raw).hexdigest(),"raw_bytes":len(raw),
          "body_sha256":hashlib.sha256(body).hexdigest(),"body_bytes":len(body),
          "tokens":length,"token_ids_le_i64_sha256":hashlib.sha256(ids.tobytes()).hexdigest(),
          "partition_boundaries":list(cuts)}
        for index,part in enumerate(PARTITIONS):
            split=role+"_"+part
            positions=sample_positions(cuts[index],cuts[index+1],COUNTS[role][index])
            contexts=np.stack([ids[p-CONTEXT:p] for p in positions])
            labels=ids[positions].copy()
            row_ids=[]
            for j,(context,label) in enumerate(zip(contexts,labels)):
                context_hash=hashlib.sha256(context.tobytes()).hexdigest()
                if context_hash in seen:
                    raise ValueError("duplicate context across sampled rows: "+seen[context_hash]+" / "+split+":"+str(j))
                seen[context_hash]=split+":"+str(j)
                row_ids.append(hashlib.sha256(context.tobytes()+np.asarray([label],dtype="<i8").tobytes()).hexdigest())
            target=out/(split+".npz")
            with open(target,"xb") as handle:
                np.savez(handle,contexts=contexts,labels=labels,positions=positions,row_ids=np.asarray(row_ids))
            manifest["splits"][split]={"file":target.name,"sha256":sha(target),
              "rows":len(labels),"context_length":CONTEXT,"start":cuts[index],"end":cuts[index+1],
              "minimum_target_position":int(positions[0]),"maximum_target_position":int(positions[-1]),
              "row_ids_sha256":hashlib.sha256(("\n".join(row_ids)+"\n").encode()).hexdigest()}
    manifest["distinct_contexts"]=len(seen)
    manifest["wall_seconds"]=time.perf_counter()-started
    create_json(out/"INPUT_MANIFEST.json",manifest)
    print(json.dumps({"manifest_sha256":sha(out/"INPUT_MANIFEST.json"),
                      "distinct_contexts":len(seen),"no_model_loaded":True},sort_keys=True))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("tokenizer","frankenstein","time-machine","out"):
        parser.add_argument("--"+name,required=True)
    prepare(parser.parse_args())

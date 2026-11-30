"""Download immutable provider Parquets and create canonical byte files without combining splits."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

REV="b08601e04326c79dfdd32d625aee71d232d685c3"
HASH={"train":"e83889baabc497075506f91975be5fac0d45c5290b6b20582c8cd1e853d0c9f7",
      "validation":"204929b7ff9d6184953f867dedb860e40aa69c078fc1e54b3baaa8fb28511c4c",
      "test":"5f1bea067869d04849c0f975a2b29c4ff47d867f484f5010ea5e861eab246d91"}

def prepare(directory):
    import pyarrow.parquet as pq
    directory.mkdir(parents=True,exist_ok=True)
    manifest={"release":"Salesforce/wikitext wikitext-2-raw-v1","revision":REV,"partitions":{}}
    texts={}
    for part,checksum in HASH.items():
        file=directory/(part+".parquet")
        if not file.exists():
            url=f"https://huggingface.co/datasets/Salesforce/wikitext/resolve/{REV}/wikitext-2-raw-v1/{part}-00000-of-00001.parquet?download=true"
            with urlopen(url,timeout=90) as stream:payload=stream.read()
            assert hashlib.sha256(payload).hexdigest()==checksum
            file.write_bytes(payload)
        payload=file.read_bytes()
        assert hashlib.sha256(payload).hexdigest()==checksum
        lines=pq.read_table(file,columns=["text"]).column(0).to_pylist()
        assert all(isinstance(line,str) for line in lines)
        out=b"".join((line if line.endswith("\n") else line+"\n").encode("utf-8") for line in lines)
        (directory/(part+".bytes")).write_bytes(out)
        texts[part]=out
        manifest["partitions"][part]={"source_bytes":len(payload),"source_sha256":checksum,
            "rows":len(lines),"utf8_bytes":len(out),"stream_sha256":hashlib.sha256(out).hexdigest(),"unique_bytes":len(set(out)),
            "full_blocks":(len(out)-1)//64,"targets":((len(out)-1)//64)*64}
    groups={p:[text[i:i+65] for i in range(0,len(text)-64,64)] for p,text in texts.items() if p!="train"}
    need=set(groups["validation"]+groups["test"]);found=set()
    tr=texts["train"]
    for i in range(len(tr)-64):
        chunk=tr[i:i+65]
        if chunk in need:found.add(chunk)
    for part,arr in groups.items():manifest["partitions"][part]["exact_train_match_blocks"]=sum(b in found for b in arr)
    (directory/"manifest.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("data",type=Path);a=p.parse_args();prepare(a.data)

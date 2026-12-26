"""Offline conversion only. Store corpus rows outside Git."""
from hashlib import sha256
import json
from pathlib import Path
import sys

REV = "b08601e04326c79dfdd32d625aee71d232d685c3"
FILES = dict(train="e83889baabc497075506f91975be5fac0d45c5290b6b20582c8cd1e853d0c9f7",
             test="5f1bea067869d04849c0f975a2b29c4ff47d867f484f5010ea5e861eab246d91")


def convert(directory):
    import pyarrow.parquet as pq
    for split,digest in FILES.items():
        path = directory/(split+".parquet")
        if sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError(split)
        lines = pq.read_table(path,columns=["text"]).column("text").to_pylist()
        raw = json.dumps(lines,separators=(",",":"),ensure_ascii=True).encode()
        (directory/(split+".json")).write_bytes(raw)
        print(split,len(lines),sha256(raw).hexdigest())


if __name__=="__main__":
    convert(Path(sys.argv[1]))

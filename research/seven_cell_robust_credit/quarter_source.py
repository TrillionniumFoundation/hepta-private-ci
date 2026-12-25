import base64
import json
from pathlib import Path
import sys
import zlib
from quarter_past import LOCK,HERE,pin,put,digest,check
from quarter_tensor import grid


if __name__=="__main__":
    file,dest=map(Path,sys.argv[1:])
    lock=HERE/"quarter_lock.json"
    check(digest(lock)==LOCK,"selection")
    raw=file.read_bytes()
    code=base64.b85encode(zlib.compress(raw,9))
    body=b"import base64,zlib\nDATA=zlib.decompress(base64.b85decode("+repr(code).encode()+b"))\n"
    program=HERE/"quarter_tensor.py"
    put(dest,body+program.read_bytes())
    result=grid(raw,False)
    check(result["table"]==json.loads(lock.read_bytes())["groups"][-1]["all_past"],"menu")
    print(json.dumps(dict(result=result,input=pin(raw),program=digest(program),source=digest(dest)),
                     sort_keys=True,indent=2))

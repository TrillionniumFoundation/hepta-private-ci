"""Construct a private accelerator source from A and B summaries. No test outcomes."""
from base64 import b85encode
import json
from pathlib import Path
import sys
import zlib

from sense_prepare import HERE,check,digest,pin,put
from sense_surface import grid

LOCK="ad6926aa841906decd755408ceb616cc2f00faccbdc5027eab8d2d766de85a03"


def build(file,dest):
    check(digest(HERE/"sense_lock.json")==LOCK,"reference")
    ref=json.loads((HERE/"sense_lock.json").read_bytes())
    data=file.read_bytes()
    check(pin(data)==ref["reduced"],"summary")
    prefix=b"import base64,zlib\nDATA=zlib.decompress(base64.b85decode("+repr(b85encode(zlib.compress(data,9))).encode()+b"))\n"
    put(dest,prefix+(HERE/"sense_surface.py").read_bytes())
    result=grid(data,False)
    check(result["net"]==ref["net"] and result["actions"]==ref["actions"],"registered HIA surface")
    return dict(result=result,generated=digest(dest),input=ref["reduced"],program=digest(HERE/"sense_surface.py"))


if __name__=="__main__":
    print(json.dumps(build(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))

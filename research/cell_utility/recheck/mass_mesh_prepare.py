"""Prepare four research shards from the pinned public MASSIVE projection."""
from base64 import b64encode
from hashlib import sha256
import struct
import sys
from .mass_inputs import data,admit,code,read_array,checked,need,T


def prepare(root):
    x,y,lang,owner,flags,_ = data(root)
    ix,_ = admit(y,lang,flags)
    raw = read_array(root,"m","features",checked(root,"m"),(T,63))
    blobs = []
    for j in range(4):
        rows = ix[lang[ix]==j]
        pack = b"".join(struct.pack("<HB",i,y[i])+raw[i].tobytes() for i in rows)
        need(len(pack)==[37,25,25,27][j]*66,"training rows")
        blobs.append(pack)
    return blobs


if __name__=="__main__":
    docs = prepare(sys.argv[1])
    print(code([[sha256(b).hexdigest(),b64encode(b).decode()] for b in docs]))

"""Fields for the post-freeze byte-identical voice transport."""
from pathlib import Path
import sys,struct,hashlib,zlib,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from projection import BLOCK,OFFSET,LENGTH,require,RATE

START,END=6528,8960
HEADER=struct.Struct('<4sHH32s')
NAMES=('pace','gap','base','loss','tilt','blend','stress','breath','fric','lift','nose')
def sha(data):return hashlib.sha256(data).hexdigest()
def pack(page):
    raw=np.frombuffer(page,'u1')
    require(len(raw)==71680 and raw.max()<=1)
    return np.packbits(raw,bitorder='little').tobytes()


def unwrap(packed):
    region=packed[START:END]
    magic,n,size,digest=HEADER.unpack_from(region)
    require(magic==b'SAV1' and len(region)==END-START and
            0<n<=len(region)-HEADER.size and 0<size<=16384)
    data=region[HEADER.size:HEADER.size+n]
    require(bytes.fromhex(sha(data))==digest and not any(region[HEADER.size+n:]))
    q=zlib.decompressobj()
    raw=q.decompress(data,size+1)
    require(len(raw)==size and q.eof and not q.unused_data and not q.unconsumed_tail)
    return json.loads(raw)

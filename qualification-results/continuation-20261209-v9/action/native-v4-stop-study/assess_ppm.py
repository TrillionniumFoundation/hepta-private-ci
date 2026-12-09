"""Independent P6/HGC2 result owner. Accepts completed physical media and an integer reference."""
import hashlib,json,struct,sys
from pathlib import Path
def score(path,target):
    data=Path(path).read_bytes();i=cursor=0;image=bytearray()
    while i<len(data):
        if data[i:i+4]!=b'HGC2':raise ValueError('image commit frame header')
        modality,start,units,nbytes=struct.unpack('<BIII',data[i+4:i+17]);i+=17
        if modality!=0 or not units or start!=cursor or i+nbytes>len(data):raise ValueError('image frame cursor')
        image+=data[i:i+nbytes];i+=nbytes;cursor+=units
    if cursor!=16:raise ValueError('partial delivery')
    hdr=b'P6\n16 16\n255\n'
    if len(image)!=len(hdr)+768 or not image.startswith(hdr) or len(target)!=768:raise ValueError('RGB shape')
    sse=sum((a-b)**2 for a,b in zip(image[len(hdr):],target,strict=True))
    return dict(sse=sse,mse=sse/(768*255**2),ppm_sha=hashlib.sha256(image).hexdigest(),frames_sha=hashlib.sha256(data).hexdigest(),bytes=len(image))
if __name__=='__main__':
    rows=json.load(sys.stdin)
    print(json.dumps([score(item['file'],Path(item['target']).read_bytes()) for item in rows],sort_keys=True))

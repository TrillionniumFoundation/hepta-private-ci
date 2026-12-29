"""Separate read-only evaluator. No image file rows are decoded at module import."""
from hashlib import sha256
import gzip
from pathlib import Path
import sys

PIN = "09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22"


def must(ok,why):
    if not ok:
        raise ValueError(why)


def integer(raw):
    value = float(raw)
    must(value.is_integer(),"integer record")
    return int(value)


def rows(lines,phase):
    seen = set()
    chosen = {}
    for row in lines:
        prefix,opaque = row.rsplit(b",",1)
        pixels = bytes(integer(v) for v in prefix.split(b","))
        must(len(pixels)==64 and max(pixels)<=16,"pixels")
        if pixels in seen:
            continue
        seen.add(pixels)
        key = sha256(b"digit-try-v1\0"+pixels).digest()
        if (key[0]<128)==(phase=="adapt"):
            must(key not in chosen,"digest collision")
            chosen[key] = pixels,opaque
    return [(k,chosen[k]) for k in sorted(chosen)]


def issue(chain,token,stage,pred):
    return sha256(chain+b"submit"+token+bytes([stage,pred])).digest()


def receive(chain,bit):
    return sha256(chain+b"feedback"+bytes([bit])).digest()


def stop(chain,token):
    return sha256(chain+b"stop"+token).digest()


def serve(phase,tag,start,lines):
    must(phase in ("adapt","held") and start in (-1,0,1,2,3) and tag.isalnum(),"identity")
    items = rows(lines,phase)
    group = sha256(b"".join(k for k,_ in items)).digest()
    state = sha256(b"digits/1"+phase.encode()+tag.encode()+bytes([start+1])+group).digest()
    print(len(items),group.hex(),state.hex(),flush=True)
    for key,(image,opaque) in items:
        print(image.hex(),flush=True)
        blocked = set()
        hit = False
        first = max(start,0)
        while True:
            command = input().split()
            if command==["stop"]:
                must(blocked,"empty task")
                state = stop(state,key)
                break
            must(not hit and len(blocked)<(1 if start>=0 else 4),"invalid continuation")
            index,pred,proof = command
            stage = first+len(blocked)
            p = int(pred)
            must(int(index)==stage and p in range(10) and p not in blocked,"answer")
            state = issue(state,key,stage,p)
            must(proof==state.hex(),"uncommitted")
            # Decode the selected target only after verifying the commitment.
            target = integer(opaque)
            must(target in range(10),"target")
            hit = p==target
            blocked.add(p)
            state = receive(state,int(hit))
            print(int(hit),flush=True)
    print(state.hex(),flush=True)


def artificial():
    # Fixture for the parser only. No data file is opened.
    return [b",".join([str((r*7+i*i+3*r*i)%17).encode() for i in range(64)]
                       +[str(r%10).encode()]) for r in range(17)]


if __name__=="__main__":
    _,file,phase,tag,first = sys.argv
    if file=="--synthetic":
        lines = artificial()
    else:
        raw = Path(file).read_bytes()
        must(sha256(raw).hexdigest()==PIN,"unexpected data")
        lines = gzip.decompress(raw).splitlines()
        must(len(lines)==1797,"source size")
    serve(phase,tag,int(first),lines)

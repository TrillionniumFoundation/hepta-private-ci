"""Custody process. Do not forward metadata, identifiers, or original WAV containers."""
import base64
from hashlib import sha256, sha1
import io
import json
from pathlib import Path
from struct import pack, unpack
import sys
import wave

HERE = Path(__file__).resolve().parent
PANEL = "68b22abc9596d4f9c4a77283fb65e5e93088a5967fe7aa5709edb9577c165942"
TAPS = (-2,0,6,0,-18,0,78,128,78,0,-18,0,6,0,-2)


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return sha256(raw).hexdigest()


def key(data):
    return json.dumps(data, sort_keys=True, separators=(",",":"), allow_nan=False).encode("ascii")


def enc(raw):
    return base64.b64encode(raw).decode("ascii")


def down(raw):
    x = (0,)*7+unpack("<16000h",raw)+(0,)*7
    taps = [(i,k) for i,k in enumerate(TAPS) if k]
    values = []
    for j in range(0,16000,2):
        v = (128+sum(k*x[j+i] for i,k in taps))//256
        values.append(max(-32768,min(32767,v)))
    return pack("<8000h",*values)


def prepare(data):
    raw = (HERE/"sayroute_panel.json").read_bytes()
    need(sha(raw)==PANEL,"manifest")
    p = json.loads(raw)
    blobs = json.loads(data)
    need(key(blobs)+b"\n"==data and len(blobs)==214 and set(blobs)=={r["sha"] for r in p["rows"]},"sources")
    seen = set()
    def read(r):
        buf = base64.b64decode(blobs[r["sha"]],validate=True)
        need(len(buf)==r["size"] and enc(buf)==blobs[r["sha"]],"source size")
        need(sha1(b"blob "+str(len(buf)).encode()+b"\0"+buf).hexdigest()==r["sha"],"identity")
        foreign = r["split"]=="foreign"
        with wave.open(io.BytesIO(buf),"rb") as f:
            rate = 8000 if foreign else 16000
            need((f.getnchannels(),f.getframerate(),f.getsampwidth(),f.getcomptype())==
                 (1,rate,2,"NONE"),"format")
            pcm = f.readframes(f.getnframes())
            need(len(pcm)==f.getnframes()*2 and (foreign or len(pcm)==32000),"frames")
        audio = pcm if foreign else down(pcm)
        need(audio not in seen,"duplicate signal")
        seen.add(audio)
        return enc(audio)
    templates = [read(r) for r in p["rows"] if r["split"]=="cal"]
    tests = [(r["sha"],read(r),r) for r in p["rows"] if r["split"]!="cal"]
    for i in range(p["copies"]):
        tests.append(("quiet/"+str(i),enc(bytes(16000)),dict(split="quiet",group=11,label=None)))
    tests.sort(key=lambda v:sha((p["order"]+v[0]).encode()))
    need(len(templates)==60 and len(tests)==164,"size")
    return key(templates)+b"\n",key([t[1] for t in tests])+b"\n",[t[2] for t in tests]


if __name__=="__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==2 and sys.argv[1] in ("--cal","--exam"),
         "use -IB --cal or --exam")
    payload = sys.stdin.buffer.read(8000001)
    need(len(payload)<=8000000,"byte quota")
    sys.stdout.buffer.write(prepare(payload)[int(sys.argv[1]=="--exam")])

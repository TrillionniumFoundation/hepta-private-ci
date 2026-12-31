"""Two disjoint public source packages. Inference receives only anonymous PCM."""
import base64
from hashlib import sha1
import io
import json
from pathlib import Path
import sys
import wave

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from sayroute_custody import key, sha, need, enc, down

PIN = "5f10e85659ee1cb36b17c71e104d4a70367748697372bdae62c9d2ccc7558d0a"
CAL60 = "3d14267c172ef859e537de469c7b6894814df7d34396a1711cbbf7c7ac14f8fb"


def take(mode, raw):
    manifest = (HERE/"saycomp_panel.json").read_bytes()
    need(sha(manifest)==PIN,"metadata")
    panel = json.loads(manifest)
    cal = mode=="--cal"
    rows = panel["calibration" if cal else "exam"]
    objects = json.loads(raw)
    need(key(objects)+b"\n"==raw and len(objects)==(168 if cal else 108) and
         set(objects)=={r["sha"] for r in rows},"original objects")
    if not cal:
        rows = sorted(rows,key=lambda x:sha((panel["order"]+x["sha"]).encode()))
    values = []
    for r in rows:
        b = base64.b64decode(objects[r["sha"]],validate=True)
        need(len(b)==r["size"]==32044 and enc(b)==objects[r["sha"]],"size")
        need(sha1(b"blob 32044\0"+b).hexdigest()==r["sha"],"identity")
        with wave.open(io.BytesIO(b),"rb") as f:
            need((f.getnchannels(),f.getframerate(),f.getsampwidth(),f.getcomptype(),f.getnframes())==
                 (1,16000,2,"NONE",16000),"format")
            values.append(enc(down(f.readframes(16000))))
    need(len(set(values))==len(values),"duplicate signal")
    if cal:
        need(sha(key(values[:60])+b"\n")==CAL60,"original 60")
    return key(values)+b"\n",rows


if __name__=="__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==2 and sys.argv[1] in ("--cal","--exam"),
         "use -IB --cal or --exam")
    raw = sys.stdin.buffer.read(7500001)
    need(len(raw)<=7500000,"size")
    sys.stdout.buffer.write(take(sys.argv[1],raw)[0])

"""Read the pinned panel, predict using PCM only, then score a sealed aggregate trial.

The repository or local object folder is supplied by the investigator. Only
waveforms named by the calibration panel and the requested split can be opened.
The script does not acquire any files or read a microphone.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import wave
from fractions import Fraction
import numpy as np
if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parent))
import human_digit as model

HERE = Path(__file__).resolve().parent
PIN = "09d3faf2d2b63914fad5bc85fa4684082bfe1b49d22eed7ba3207e3a6c6f2c40"
VERSION = "26eb9aaf76e81b692f806f9140c2d2777410d7a1"
DIGEST = "55f431caab7d0fb0a0602609fa184d813d933097214558381b9e0f0bc5ebbd93"
BATCHES = {"cal":((1,2,3),range(15,17)), "dev":((4,),range(17,19)),
           "test":((5,6),range(20,25))}


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def h(raw):
    return hashlib.sha256(raw).hexdigest()


def manifest():
    raw = (HERE/"human_digit_manifest.json").read_bytes()
    require(h(raw)==PIN and h(Path(model.__file__).read_bytes())==DIGEST,"locked files")
    data = json.loads(raw)
    require(data["commit"]==VERSION,"source version")
    rows = data["rows"]
    expected = [(s,g,d,t) for s,(gs,takes) in BATCHES.items()
                for g in gs for d in range(10) for t in takes]
    require([(r["split"],r["group"],r["digit"],r["take"]) for r in rows]==expected,
            "panel order")
    require(len(set(r["sha"] for r in rows))==180,"non-unique object")
    return rows


def loader(repo=None,objects=None):
    require((repo is None)!=(objects is None),"supply one local source")
    if repo is not None:
        root = Path(repo)/"recordings"
        groups = sorted({p.stem.split("_")[1] for p in root.glob("*.wav")})
        require(len(groups)==6,"snapshot group count")
    def read(rec):
        if objects is not None:
            path = Path(objects)/rec["sha"]
        else:
            key = groups[rec["group"]-1]
            path = root/f"{rec['digit']}_{key}_{rec['take']}.wav"
        raw = path.read_bytes()
        digest = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        require(len(raw)==rec["size"] and digest==rec["sha"],"pinned bytes")
        with wave.open(io.BytesIO(raw),"rb") as wav:
            require(wav.getnchannels()==1 and wav.getframerate()==8000 and
                    wav.getsampwidth()==2 and wav.getcomptype()=="NONE","PCM format")
            y = wav.readframes(wav.getnframes())
            require(len(y)==2*wav.getnframes(),"short recording")
            return y
    return read


def controls(split):
    for w in model.NEGATIVES:
        pcm = model._synthesize(w,"rms")
        if split=="test":
            pcm = bytes(1216)+(np.frombuffer(pcm,dtype="<i2")//2).astype("<i2").tobytes()+bytes(848)
        yield pcm
    yield bytes(16000)
    yield b"\x0a\x00"*8000


def eval_rows(rows,split):
    require(split in ("dev","test"),"evaluation only")
    return sorted((r for r in rows if r["split"]==split),
                  key=lambda r:h(("human-digit/v1/"+r["sha"]).encode("ascii")))


def infer(split,read):
    rows = manifest()
    reader = model.Reader(read(r) for r in rows if r["split"]=="cal")
    predictions = []
    for rec in eval_rows(rows,split):
        predictions.append(reader.score(read(rec))["heads"])
    control_seen = hashlib.sha256()
    for pcm in controls(split):
        predictions.append(reader.score(pcm)["heads"])
        control_seen.update(len(pcm).to_bytes(8,"big"))
        control_seen.update(pcm)
    return {"manifest":PIN,"model":DIGEST,"split":split,
            "predictions":predictions,"control_sha256":control_seen.hexdigest()}


def score(raw,seal,split):
    require(h(raw)==seal,"prediction seal")
    state = json.loads(raw)
    require((state["split"],state["model"],state["manifest"])==(split,DIGEST,PIN),"version")
    records = eval_rows(manifest(),split)
    pred = state["predictions"]
    n = len(records)
    require(len(pred)==n+10,"row count")
    require(all(set(p)==set(model.HEADS) and
                all(y is None or (type(y) is int and 0<=y<=9) for y in p.values())
                for p in pred),"prediction domain")
    groups = set(r["group"] for r in records)
    def summarize(k):
        by_digit = [[0,0,0] for _ in range(10)]
        active,erroneous = set(),set()
        for r,row in zip(records,pred[:n],strict=True):
            a,x,g = r["digit"],row[k],r["group"]
            by_digit[a][2 if x is None else int(a!=x)] += 1
            if x is not None:
                active.add(g)
                if x!=a:
                    erroneous.add(g)
        good,wrong,skip = map(sum,zip(*by_digit))
        require(good+wrong+skip==n,"mass")
        neg = sum(p[k] is not None for p in pred[n:n+8])
        silence = sum(p[k] is not None for p in pred[n+8:])
        return dict(correct=good,wrong=wrong,declined=skip,negative_false=neg,
                    silence_false=silence,active_groups=len(active),any_error_groups=len(erroneous),
                    conditional_error=str(Fraction(wrong,wrong+good)) if wrong+good else None,
                    digit_correct_wrong_declined=by_digit)
    stats = {k:summarize(k) for k in model.HEADS}
    ref,main = stats["balanced"],stats["selective"]
    for row in pred:
        require(row["selective"] is None or row["selective"]==row["balanced"],
                "selective branch changed digit")
    mass = n-ref["declined"]
    matched = str(Fraction(ref["correct"]*(n-main["declined"]),mass)) if mass else None
    return {"split":split,"manifest":PIN,"model":DIGEST,"seal":seal,
            "recordings":n,"speakers":len(groups),"negative_controls":8,"silences":2,
            "controls_sha256":state["control_sha256"],"heads":stats,
            "expected_correct_same_count_uniform_retention_among_digit_answers":matched}


def main():
    global model,DIGEST
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("infer","score"))
    parser.add_argument("split",choices=("dev","test"))
    parser.add_argument("private",type=Path)
    parser.add_argument("--seal")
    parser.add_argument("--channel",action="store_true",help="use the second channel-normalized hand design")
    route = parser.add_mutually_exclusive_group()
    route.add_argument("--repo",type=Path)
    route.add_argument("--objects",type=Path)
    opts = parser.parse_args()
    if opts.channel:
        import human_digit_channel as model
        DIGEST = "0ab3761efe6959e9a5c5a90a902372ab5f6c7ea180325d92464dcdb1d1779767"
    if opts.stage=="infer":
        raw = (json.dumps(infer(opts.split,loader(opts.repo,opts.objects)),sort_keys=True,
                          separators=(",",":"))+"\n").encode()
        with opts.private.open("xb") as f:
            f.write(raw)
        print(h(raw))
    else:
        require(opts.seal,"missing prediction seal")
        print(json.dumps(score(opts.private.read_bytes(),opts.seal,opts.split),
                         indent=2,sort_keys=True))


if __name__=="__main__":
    main()

"""Read the old validation file only. Build a private label-free feature cache."""
from hashlib import sha256, file_digest
import io
import json
import os
from pathlib import Path
import sys

for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key] = "1"
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parents[2])]
import numpy as np
import pyarrow.parquet as pq
from scipy.io import wavfile
from meta_source import SourceSet, need
from openmic_eval import down,pcm
from openmic_filter import BAD,Gate,descriptor
import openmic_panel as panel

VALID = "06683ef0761319a415ee516939c64b9b7a20be0b6bb17ce8d2b6e36abe373a46"
BANK = "da32f5c22c91cd9f2b65a21faeba20765c78287f1c937bc810f1d86e2dc44b72"
CUT = [296149,364287,838452,21912]
Q = 4096
N = 9982
SIZES = {"valid":N,"audio":120,"flite":148}


def sha(raw):
    return sha256(raw).hexdigest()


def file_sha(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"


def save(path, obj):
    b = encode(obj)
    with path.open("xb") as f:
        f.write(b)
    return sha(b)


def checked(path, token):
    raw = path.read_bytes()
    need(sha(raw) == token, "private artifact digest")
    return json.loads(raw)


def valid(path):
    need(path.stat().st_size == 291783181 and file_sha(path)==VALID, "validation source")
    f = pq.ParquetFile(path)
    need(f.metadata.num_rows==N,"validation size")
    return f


def provenance():
    terms = ("pacoustic_data.py","openmic_eval.py","openmic_filter.py","openmic_panel.py",
             "human_digit.py","voice_cell.py","voice_law.py","vowel_cell.py","vowel_weights.json",
             "margin_cell.py","margin_weights.json","duet_eval.py","duet_source.py",
             "hia_action.py","meta_source.py")
    return {n:file_sha(HERE/n) for n in terms}


def decode(blob):
    rate,x = wavfile.read(io.BytesIO(blob))
    need(rate==16000 and x.dtype==np.int16 and x.ndim==1,"audio format")
    return x.astype("<i2",copy=False).tobytes()


def observe(x, ident, gate):
    from margin_cell import audio_one
    from vowel_cell import evidence_rows,vowel_evidence,Q as VQ
    raw = pcm(x)
    old,r = audio_one(x)
    old = list(map(int,old))
    q = gate.scores(raw)
    f = descriptor(raw)
    u = np.zeros(32)
    if f is not None:
        z = f[1]
        mean = z.mean(0)
        theta = np.asarray(evidence_rows(vowel_evidence(x))[0][:3])/VQ
        # Quantize BEFORE subtracting time averages in the field transformation.
        h = np.r_[1., 2*mean[:12], mean[-3:]]
        onset,tail = z[:5].mean(0),z[-5:].mean(0)
        aux = np.r_[2*onset[:3],2*tail[:3],onset[-1],old[1:3],
                    np.array(old[3:])/250.,theta,q[0]/CUT[0]-1,q[2]/CUT[2]-1]
        u = np.r_[h,aux]
    need(u.shape==(32,) and np.isfinite(u).all(),"descriptor")
    return dict(id=ident,pcm=sha(raw),z=np.rint(Q*u.clip(-1,1)).astype("i8").tolist(),
                old=old,q=q,receipt=r)


def build(vm,audio,path,out):
    source_file = valid(path)
    voices = panel.probe()
    need(voices["ready"],"voices")
    source = SourceSet(vm)
    source.bind()
    import duet_source as ds
    from duet_eval import decode as wav48
    clips = []
    for oid,_,n in ds.catalog(audio):
        b = ds.verify((audio/(oid+".wav")).read_bytes(),oid,n)
        x = wav48(b)
        clips.append((sha(pcm(x)),sha(b),x))
    clips.sort(key=lambda t:t[0])
    need(len({t[0] for t in clips})==600,"unique source")
    gate = Gate([pcm(x) for i,(_,_,x) in enumerate(clips) if i%5>=2],
                [pcm(x) for _,_,x in clips[1::5]])
    need(sha(gate.bank.astype("<f8").tobytes())==BANK and list(gate.cut)==CUT,"prior fold")
    out.mkdir(mode=0o700,exist_ok=False)
    rows = []
    for batch in source_file.iter_batches(columns=["audio"],batch_size=64,use_threads=False):
        for blob in batch.column(0).field("bytes").to_pylist():
            raw = decode(blob)
            rows.append(observe(down(raw),sha(raw),gate))
    parts = dict(valid=rows,audio=[observe(x,ident,gate) for _,ident,x in clips[::5]],
                 flite=[observe(down(raw),sha(raw),gate) for v in panel.VOICES for w in panel.WORDS
                        for raw in [panel.synth(v,w)]])
    need({k:len(v) for k,v in parts.items()}==SIZES,"panel sizes")
    valid(path)
    return dict(version=1,files={k:save(out/(k+".json"),v) for k,v in parts.items()},valid=VALID,
                source=ds.SET,fold=sha(encode([t[0] for t in clips])),bank=BANK,cut=CUT,
                voices=voices,code=provenance(),loaded=len(source.check()))


def load(cache,seal):
    pin = json.loads(seal.read_bytes())
    need(pin["version"]==1 and pin["valid"]==VALID and pin["bank"]==BANK and
         pin["cut"]==CUT and pin["code"]==provenance(),"feature provenance")
    parts = {k:checked(cache/(k+".json"),pin["files"][k]) for k in SIZES}
    need({k:len(v) for k,v in parts.items()}==SIZES,"cache sizes")
    for rows in parts.values():
        for row in rows:
            a,b,c,d,e = row["old"]
            need(-1<=a<=9 and b in (0,1) and c in (0,1) and 0<=d<=1000 and 0<=e<=1000 and
                 len(row["q"])==4 and all(type(q) is int and 0<=q<=BAD for q in row["q"])
                 and len(row["z"])==32 and all(type(x) is int and abs(x)<=Q for x in row["z"]),
                 "features")
    return parts


def split(path,records,*,stage):
    need(stage in ("fit","score"),"stage")
    table = valid(path).read(columns=["speaker_id","label"],use_threads=False)
    speakers = table.column("speaker_id").to_pylist()
    # Join components by group, canonical 8 kHz PCM, or raw 16 kHz PCM.
    parent = {}
    def root(t):
        while t != parent.setdefault(t,t):
            parent[t] = parent[parent[t]]
            t = parent[t]
        return t
    def merge(x,y):
        a,b = sorted((root(x),root(y)))
        parent[b] = a
    for s,row in zip(speakers,records,strict=True):
        merge("b"+row["pcm"],"c"+row["id"])
        if s:
            merge("a"+str(s),"b"+row["pcm"])
    buckets = [int(sha(("pacoustic-1/"+root("b"+r["pcm"])).encode()),16)%5 for r in records]
    # The Arrow group contains all labels. Expose only the appropriate Python rows.
    idx = [i for i,v in enumerate(buckets) if (v==0)==(stage=="score")]
    y = table.column("label").take(idx).to_pylist()
    need(all(type(t) is int and 0<=t<=35 for t in y),"class")
    return buckets,{i:t-10 if 10<=t<20 else -1 for i,t in zip(idx,y,strict=True)}


if __name__=="__main__":
    print(encode(build(*map(Path,sys.argv[1:]))).decode(),end="")

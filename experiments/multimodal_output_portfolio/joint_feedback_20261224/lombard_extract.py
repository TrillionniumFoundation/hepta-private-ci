"""Local feature reductions for the preregistered list split. No scores or media outputs."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile
import io
import json
import os
import re
import subprocess
import tempfile
import time

import numpy as np
from scipy.io import wavfile

from lombard_source import PEOPLE, CHANNELS, check, digest, save

DATES = [3,4,5,7]
SLOT = ("blps", "bgrw", "abiw", "abcdefghijklmnopqrstuvxyz", "z123456789", "anps")


def script(s):
    code = 0
    check(len(s) == 6, "code length")
    for i,(k,letters) in enumerate(zip(s,SLOT,strict=True)):
        check(k in letters, "vocabulary")
        if i < 5:
            code = len(letters)*code + letters.index(k)
    return code


def audio(raw):
    rate, samples = wavfile.read(io.BytesIO(raw))
    check(rate == 16000 and samples.ndim == 1 and samples.dtype in (np.float32, np.int16), "speech profile")
    if len(samples) < 19200:
        return None
    active = samples[:19200].astype(float)
    if samples.dtype == np.int16:
        active /= 32768.
    check(np.isfinite(active).all(), "samples")
    def statistic(a):
        rms = np.sqrt(np.square(a.reshape(-1,4,400)).mean(2))
        return np.log1p(1000.*rms.clip(0.,1.))/np.log(1001.)
    v = statistic(active)
    check(all(np.array_equal(v[:t+1], statistic(active[:1600*(t+1)])) for t in DATES), "causal speech")
    return np.r_[v[DATES].astype(np.float32).astype(float).mean(1),v[8:].astype(np.float32).astype(float).mean()]


def video(raw, work):
    # The MOV index can be at the end. Use a private seekable descriptor.
    with tempfile.TemporaryFile(dir=work) as f:
        f.write(raw)
        f.seek(0)
        fd = f.fileno()
        p = subprocess.run(["ffmpeg","-nostdin","-xerror","-nostats","-hide_banner","-threads","1",
             "-i", f"/proc/self/fd/{fd}", "-filter_threads","1", "-map","0:v:0",
             "-vf","scale=32:32:flags=area,format=gray,showinfo","-fps_mode","passthrough",
             "-frames:v","40","-f","rawvideo","-"], pass_fds=(fd,), capture_output=True,timeout=30)
    if p.returncode != 0:
        return None
    log = p.stderr.decode("utf-8","replace")
    grid = re.findall(r"config in time_base: (\d+)/(\d+)",log)
    entries = re.findall(r" n:\s*(\d+) pts:\s*(-?\d+) pts_time:.*? duration:\s*(\d+)",log)
    count = len(p.stdout)//1024
    check(len(grid)==1 and count*1024==len(p.stdout) and len(entries)>=count, "video clock")
    if not count:
        return None
    num, den = map(int,grid[0])
    index, pts, durations = np.array(entries[:count],np.int64).T
    check(0 < num <= den and pts[0]==0 and np.array_equal(index,np.arange(count)) and
          (np.diff(pts)>0).all() and (durations>0).all(), "presentation")
    # Strictly prior samples in the original time base. Frame k covers [pts,pts+duration).
    stamps = 20*num*pts
    cuts = den*np.arange(1,25,dtype=np.int64)
    if 20*num*(pts[-1]+durations[-1]) < cuts[-1]:
        return None
    at = np.searchsorted(stamps,cuts,side="left")-1
    check(at.min()>=0 and np.all(stamps[at]<cuts) and all(
        np.array_equal(at[:2*t],np.searchsorted(stamps[stamps<t*den*2],cuts[:2*t],side="left")-1)
        for t in (4,5,6,8)), "presentation prefix")
    if np.any(20*num*(pts[at]+durations[at]) < cuts):
        return None
    a = np.frombuffer(p.stdout,np.uint8).reshape(count,32,32)[at].astype(np.int32).reshape(12,2,32,32)
    im = (a[:,1].reshape(12,8,4,8,4).mean((2,4))/255.).astype(np.float32).astype(float).mean((1,2))
    motion = (np.abs(a[:,0]-a[:,1]).reshape(12,4,8,4,8).mean((2,4))/255.).astype(np.float32).astype(float)
    return np.r_[im[DATES],im[-1]], np.r_[motion[DATES].mean((1,2)),motion[8:].mean()]


def encode(code, e, v):
    im,motion = v
    w = np.asarray([code,*np.rint(im*65535.)],dtype="<u2").view(np.uint8)
    one = np.r_[np.rint(e*255.),np.rint(np.log1p(1000.*motion)/np.log(1001.)*255.)]
    check(w.shape==(12,) and one.shape==(10,) and one.min()>=0 and one.max()<=255,"format")
    return np.r_[w,one.astype(np.uint8)]


def roster(z, i, kind):
    ext = "wav" if kind == "audio" else "mov"
    records = {}
    rejected = ambiguous = 0
    for entry in z.infolist():
        if entry.is_dir():
            continue
        name = Path(entry.filename).name
        if name.startswith("."):
            continue
        if "wrong" in name.lower():
            rejected += 1
            continue
        r = re.fullmatch(rf"s{i}_([pl])_([a-z0-9]{{6}})\.{ext}",name)
        if r is None and re.fullmatch(rf"s{i}_1_50_15_r_[a-z0-9]{{6}}\.{ext}",name):
            # No unambiguous p/l speech condition in this alternative release name.
            ambiguous += 1
            continue
        check(r is not None, "file grammar")
        key = r.groups()
        check(key not in records,"ambiguous recording")
        records[key] = entry
    return records, rejected, ambiguous


def collect(root,i,workers=2):
    check(i in PEOPLE, "trial scope")
    meta = json.loads((root/f"source-{i}.json").read_bytes())
    paths = [root/f"{k}_s{i}.zip" for k in CHANNELS]
    check(all(digest(p)==meta[k]["sha256"] for k,p in zip(CHANNELS,paths)),"archive identity")
    with ZipFile(paths[0]) as a, ZipFile(paths[1]) as b, ZipFile(paths[2]) as c:
        files = (a,b,c)
        addr, errors, ambiguous = zip(*(roster(z,i,k) for z,k in zip(files,CHANNELS)))
        todo = sorted(set.intersection(*map(set,addr)))

        def read_one(key):
            raw = [z.read(d[key]) for z,d in zip(files,addr)]
            e = audio(raw[0])
            if e is None:
                return "audio",None
            f = video(raw[1],root)
            s = video(raw[2],root)
            if f is None or s is None:
                return "front" if f is None else "side",None
            code = script(key[1])
            return key[0],np.stack([encode(code,e,v) for v in (f,s)])

        with ThreadPoolExecutor(workers) as pool:
            v = list(pool.map(read_one,todo))
    count = Counter(k for k,_ in v)
    data = {k:np.stack([q for name,q in v if name==k]) for k in ("l","p")}
    for k, rows in data.items():
        check(rows.shape == (count[k],2,22) and 30<=count[k]<=50 and rows.dtype==np.uint8, "coverage")
        check(np.array_equal(rows[:,0,:2],rows[:,1,:2]) and
              np.array_equal(rows[:,0,12:17],rows[:,1,12:17]), "two views")
    dest = root/f"paired-{i}.npz"
    tmp = root/f"paired-{i}.tmp"
    with tmp.open("wb") as stream:
        np.savez(stream,**data)
    tmp.replace(dest)
    info = dict(matched=len(todo),usable=sum(len(v) for v in data.values()),counts=dict(count),
                names=list(map(len,addr)),wrong=list(errors),ambiguous=list(ambiguous),features=digest(dest),
                source=digest(Path(__file__)),files=meta)
    save(root/f"loaded-{i}.json",info)
    return info


def run(root,workers,remove):
    start=time.monotonic()
    for i in PEOPLE:
        done = root/f"loaded-{i}.json"
        if done.exists():
            first = "392e0b824580262c260c44e1487b5f8f698d1838e1e6cdaa9daa30ee3af88ca9"
            history = json.loads(done.read_bytes())
            old = history["source"] == first and i in (2,3,4)
            pcm = "14e4fb15f5ed72a76543b07d8ead13d768b6dcdf126bd3cb1fb3ca9530b47fcf"
            middle = history["source"] == pcm and i in (5,6,7,12)
            check(history["source"] == digest(Path(__file__)) or
                  (middle and digest(Path("lombard_extract_pcm.py")) == pcm) or
                  (old and digest(Path("lombard_extract_float.py")) == first), "loader drift")
            check(digest(root/f"paired-{i}.npz")==history["features"],"data drift")
            continue
        if not (root/f"source-{i}.json").exists():
            print("pending archive",i,flush=True)
            break
        record = collect(root,i,workers)
        print("paired",i,record["counts"],round(time.monotonic()-start,1),flush=True)
        if remove:
            for k in CHANNELS:
                path = root/f"{k}_s{i}.zip"
                check(digest(path) == record["files"][k]["sha256"], "removed archive")
                path.unlink()


if __name__ == "__main__":
    import sys
    os.umask(0o077)
    run(Path(os.environ["LOMBARD"]), int(sys.argv[1]), "--remove" in sys.argv)

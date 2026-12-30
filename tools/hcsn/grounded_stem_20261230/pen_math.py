"""Non-commercial research verification of fixed handwritten-digit edits, aggregate-only."""
import argparse
import gzip
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
import tempfile
import xml.etree.ElementTree as ET

import numpy as np

if __package__:
    from . import pen_orbit_local as local
else:
    import pen_orbit_local as local

o, m, trial = local.o, local.m, local.trial
HERE = Path(__file__).resolve().parent
SOURCES = {"full": ("https://storage.googleapis.com/mathwriting_data/mathwriting-2024.tgz",
                    3096141721, "f2d59c44a545347a5f67ac70fef7a13d"),
           "excerpt": ("https://storage.googleapis.com/mathwriting_data/mathwriting-2024-excerpt.tgz",
                       1620634, "b666a5e0be5577ca54f01eb9094c44d3")}


def verify():
    lock = (HERE / "PEN_MATH_FROZEN.sha256").read_bytes()
    for line in lock.decode().splitlines():
        pin, file = line.split("  ")
        root = o.REF if file.startswith("parent/") else HERE
        if m.digest((root / file.removeprefix("parent/")).read_bytes()) != pin:
            raise ValueError("changed source "+file)
    o.repair.verify()
    return m.digest(lock)


def ink(raw):
    root = ET.fromstring(raw)
    tags = lambda t: [k for k in root.iter() if k.tag.rsplit("}",1)[-1]==t]
    labels = [(k.text or "").strip() for k in tags("annotation") if k.get("type")=="label"]
    if len(labels)!=1:
        raise ValueError("label count")
    if not re.fullmatch(r"[0-9]", labels[0]):
        return None
    channels = [(k.get("name") or "").upper() for k in tags("channel")]
    x, y = (channels.index("X"),channels.index("Y")) if channels else (0,1)
    strokes = []
    for trace in tags("trace"):
        points = []
        for item in (trace.text or "").split(","):
            if item.strip():
                values = item.strip().lstrip("!").split()
                xx, yy = float(values[x]), float(values[y])
                if not (math.isfinite(xx) and math.isfinite(yy)):
                    raise ValueError("coordinate")
                points.append((xx,yy))
        if points:
            strokes.append(points)
    return labels[0],o.repair.resample(strokes)


def archive(stream):
    seen, digits = set(), []
    with gzip.GzipFile(fileobj=stream,mode="rb") as binary:
        with tarfile.open(fileobj=binary,mode="r|",bufsize=1024**2) as tar:
            while True:
                item = tar.next()
                if item is None:
                    break
                tar.members.clear()
                path = PurePosixPath(item.name)
                if not item.isfile() or path.parent.name!="symbols" or path.suffix.lower()!=".inkml":
                    continue
                if path.name in seen or item.size>8_000_000:
                    raise ValueError("symbol archive")
                seen.add(path.name)
                with tar.extractfile(item) as file:
                    row = ink(file.read())
                if row is not None:
                    digits.append(row)
        # Force trailer validation even when the tar end markers precede gzip EOF.
        while binary.read(1024**2):
            pass
    return len(seen), digits


def chunks(source, block):
    url, length, tag = SOURCES[source]
    step = block or length
    for start in range(0,length,step):
        end = min(length,start+step)-1
        args = ["curl","--fail","--silent","--show-error","--location","--proto","=https",
                "--proto-redir","=https","--connect-timeout","30","--speed-limit","200",
                "--speed-time","90","--header",f'If-Match: "{tag}"']
        if block:
            # Do not buffer the archive. Verify each partial response in a bounded buffer.
            args += ["--range",f"{start}-{end}","--max-filesize",str(end-start+1),
                     "--retry","2","--write-out","%{response_code}"]
            raw = subprocess.check_output([*args,url])
            if len(raw)!=end-start+4 or raw[-3:]!=b"206":
                raise ValueError("range response")
            yield raw[:-3]
        else:
            with subprocess.Popen([*args,url],stdout=subprocess.PIPE) as proc:
                try:
                    while (buf:=proc.stdout.read(1024**2)):
                        yield buf
                    if proc.wait():
                        raise RuntimeError("archive transport failed")
                finally:
                    if proc.poll() is None:
                        proc.terminate()


class ReadStream(io.RawIOBase):
    def __init__(self, parts):
        super().__init__()
        self.parts = parts
        self.tail = memoryview(b"")
        self.total, self.hash = 0, hashlib.sha256()

    def readable(self):
        return True

    def readinto(self, dest):
        if not self.tail:
            self.tail = memoryview(next(self.parts,b""))
        n = min(len(dest),len(self.tail))
        dest[:n] = self.tail[:n]
        self.hash.update(self.tail[:n])
        self.total += n
        self.tail = self.tail[n:]
        return n

    def close(self):
        self.parts.close()
        super().close()


def fetch(which, block):
    source = ReadStream(chunks(which,block))
    with io.BufferedReader(source,1024**2) as stream:
        total, rows = archive(stream)
        if stream.read(1) or source.total!=SOURCES[which][1]:
            raise ValueError("archive length")
    return total, rows, source.hash.hexdigest()


def controls(packets, reader):
    original = json.loads((o.REF / "pen_repair_weights.json").read_bytes())
    versions = {}
    for key,history in original["lineages"].items():
        rows = [()]
        for stage in history:
            rows.append(rows[-1]+m.decode(bytes.fromhex(stage["added_hex"])))
        versions[key] = rows
    static = m.decode(bytes.fromhex(original["static_hex"]))
    same = [(r.label,r.center) for r in versions["h"][-1]]
    pred, _ = o.repair.predictions(packets,versions,static,{"same":same},reader)
    return pred


def classify(packets, reader):
    old, fields = trial.law()
    clean = [bytes(16) if p is None else p for p in packets]
    base, arms, _ = trial.run(clean,old,fields)
    preds = controls(packets,reader)
    gate = o.route_ids(base)
    metric = "joint"
    centers = [r.center for r in old]
    freq = o.metric_tables(m.features(clean),centers)[metric]
    anchors = m.initial_anchors()
    refs = o.metric_tables(m.features([p for _,p in anchors]),centers)[metric]
    tau = local.scales(np.asarray([c for c,_ in anchors]),refs,old)
    tapered = json.loads((HERE/"pen_orbit_taper_weights.json").read_bytes())["joint_pair_taper"]
    if m.digest(tau.astype("<i8").tobytes()) != tapered["derived_scale_hash"]:
        raise ValueError("scale check")
    flat, nonflat, taper = base.copy(),base.copy(),base.copy()
    for j,row in enumerate(o.unpack(fields[o.PRIMARY])):
        o.apply(nonflat if row[-1] else flat,base,gate,freq[:,j],row,True)
    if not np.array_equal(np.maximum(flat,nonflat),arms[o.PRIMARY]):
        raise ValueError("component decomposition")
    for j,row in enumerate(o.unpack(bytes.fromhex(tapered["rows_hex"]))):
        local.update(taper,base,gate,freq[:,j],o.pack(*row),tau[j])
    arms.update(flat_only=flat,nonflat_only=nonflat,joint_pair_taper=taper)
    invalid = np.array([p is None for p in packets])
    for name, scores in arms.items():
        preds[name] = np.where(invalid,-1,m.decide(scores))
    if not np.array_equal(preds["h_all_nearest"],preds["h4"]):
        raise ValueError("original score field drift")
    return preds


def evaluate(preds, truth):
    initial = preds["h0"]==truth
    focus = preds[o.PRIMARY]==truth
    report = {}
    for key, pred in preds.items():
        good = pred==truth
        report[key] = dict(correct=int(good.sum()),abstain=int((pred<0).sum()),
                           fixed=int((good & ~initial).sum()),harmed=int((~good & initial).sum()),
                           changed=int((pred!=preds["h0"]).sum()),
                           only_primary=int((focus & ~good).sum()),only_this=int((~focus & good).sum()))
    main = report[o.PRIMARY]
    rivals = ("static_field","same","plain4","dtw0","dtw_same")
    passed = (main["fixed"]>0 and main["harmed"]==0 and
              all(main["correct"]>report[k]["correct"] for k in rivals))
    return report, passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo",type=Path)
    parser.add_argument("--archive",choices=SOURCES,default="full")
    parser.add_argument("--range-mib",type=int,default=0,choices=[0,1,2,4,8,16,32,64])
    args = parser.parse_args()
    pin = verify()
    n, rows, digest = fetch(args.archive,args.range_mib*1024**2)
    out = dict(source=args.archive,url=SOURCES[args.archive][0],frozen_sha256=pin,archive_sha256=digest,
               symbols=n,digits=len(rows),primary=o.PRIMARY,primary_pass=None)
    if rows:
        with tempfile.TemporaryDirectory() as folder:
            reader = o.repair.native.Reader(args.repo,Path(folder))
            preds = classify([p for _,p in rows],reader)
        y = np.array([int(label) for label,_ in rows])
        arms, passed = evaluate(preds,y)
        counts = np.bincount(y,minlength=10)
        out.update(arms=arms,per_digit=counts.tolist(),native=reader.proof,
                   zero_arc=sum(p is None for _,p in rows))
        if args.archive=="full" and n==6423 and (counts>0).all():
            out["primary_pass"] = passed
    print(json.dumps(out,indent=2,allow_nan=False))


if __name__=="__main__":
    main()

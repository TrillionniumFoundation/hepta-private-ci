"""Exact chapter and reset-window implementation for the pinned natural-input edition."""
from hashlib import sha256
import json
from pathlib import Path
import re

BOOK="01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e"
MANIFEST="585a709bb4e1f6094f2e4b43c0c732420f0d6aacca5059179c0e0216771e7c69"
ROMAN="I II III IV V VI VII VIII IX X XI XII".split()
SPLITS=dict(train=list(range(1,9)),validation=[9,10],test=[11,12])
LIMIT=64


def sha(data):
    return sha256(data).hexdigest()


def require(ok,why):
    if not ok:
        raise ValueError(why)


def load(root,split):
    require(split in ("validation","test"),"split")
    path=Path(root)
    meta=(path/"manifest.json").read_bytes()
    require(sha(meta)==MANIFEST,"manifest")
    m=json.loads(meta)
    require(m["splits"]==SPLITS and m["original_sha256"]==BOOK,"edition")
    book=path/"pg11.txt"
    require(book.stat().st_size==m["original_bytes"]==174311,"size")
    boundaries=m["chapters"]
    require([r["chapter"] for r in boundaries]==list(range(1,13)),"chapters")
    # Development seeks only into the ten authorized chapter ranges. No read-ahead.
    chapters={}
    with book.open("rb",buffering=0) as handle:
        for i in SPLITS["train"]+SPLITS[split]:
            row=boundaries[i-1]
            handle.seek(row["offset"])
            data=handle.read(row["bytes"])
            require(handle.tell()==row["end"] and sha(data)==row["sha256"],"chapter")
            chapters[i]=data
    if split=="test":
        raw=book.read_bytes()
        require(sha(raw)==BOOK,"file digest")
        raw.decode("utf-8-sig",errors="strict")
        marks=list(re.finditer(rb"(?m)^CHAPTER ([IVXLCDM]+)\.[ \t]*\r?$",raw))
        end=re.search(rb"(?m)^\*\*\* END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK .*\*\*\*[ \t]*\r?$",raw)
        require([r[1].decode("ascii") for r in marks]==ROMAN and end is not None,"headers")
        limits=[r.start() for r in marks]+[end.start()]
        require(all((r["offset"],r["end"])==(limits[i],limits[i+1])
                    for i,r in enumerate(boundaries)),"offsets")
    return chapters


def windows(chapters,ids):
    """Full windows before tails, duplicate one input boundary byte, no duplicate targets."""
    tails=[]
    for chapter in ids:
        data=chapters[chapter]
        for start in range(0,len(data)-1,LIMIT):
            row=data[start:start+LIMIT+1]
            if len(row)==LIMIT+1:
                yield chapter,row
            else:
                tails.append((chapter,row))
    yield from tails


def targets(chapters,ids):
    return sum(len(chapters[i])-1 for i in ids)

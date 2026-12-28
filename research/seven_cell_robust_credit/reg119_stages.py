"""Reconstruct two intermediate test sources from a pinned revision in a new directory."""
from hashlib import sha256
from pathlib import Path
import sys

NAME="objective_published_commit_tests.rs"
V119="b1bd15d8b409e1e2c0152bafb8bd28a60763dcb69390ee3eb0a2027e4d14c02b"
V117="745f550752fd8c31331eae180188f83136d4f9d084ef59a7cc2ee7f3304b6f33"
V116="3e475c3561d21af8966deac0a05df0839b9ee16f3415e63e6faaf20b0dcd48d7"
TO117=[[451,455,[]],[444,445,[]],[131,131,["        let state = weak.upgrade().expect(\"active state\");"]],[122,123,[]],[52,60,[]]]
TO116=[[175,177,["    assert_eq!(*seen.lock().unwrap(), vec![published.record_digest()]);"]],[167,174,[]]]


def verify(src,pin):
    if sha256(src.encode()).hexdigest()!=pin:
        raise ValueError("source version")


def apply(src,edits,pin):
    lines=src.split("\n")
    for start,end,rows in edits:
        lines[start:end]=rows
    val="\n".join(lines)
    verify(val,pin)
    return val


def emit(directory,out):
    initial=(directory/NAME).read_bytes().decode()
    verify(initial,V119)
    source117=apply(initial,TO117,V117)
    source116=apply(source117,TO116,V116)
    out.mkdir()
    for stage,src in (("116",source116),("117",source117)):
        d=out/stage
        d.mkdir()
        with (d/NAME).open("xb") as f:
            f.write(src.encode())
    return [V116,V117,V119]


if __name__=="__main__":
    print(*emit(*map(Path,sys.argv[1:])))

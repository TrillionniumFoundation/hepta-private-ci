"""Bind the two-month packing. The original four six-month runs have a different log."""
from pathlib import Path
from hashlib import sha256
import sys


def adapt(root):
    for old,new,pin,replacements in (
            ("read_run.py","pair_read_run.py","f3cee3ea80a5e3a35a9f7aedc079fb4334546225b47420bdedaada673d984618",[
                ('"just","test","--locked","-p"','"just","test","--cargo-profile","ci-test","--offline","--locked","-p"'),
                ("index in range(4)","index in range(12)"),
                ("first,end=6*index,6*(index+1)","first,end=2*index,2*(index+1)"),
                ('glob("b*/READS.json")))==6','glob("b*/READS.json")))==2')]),
            ("read_score.py","pair_read_score.py","378b123c4072cf4762c54da4e244b78efa2b16c28f396b0d51606bdffa2acc45",[
                ("[(i,i+6,0) for i in range(0,24,6)]","[(i,i+2,0) for i in range(0,24,2)]")])):
        raw=(root/old).read_bytes()
        assert sha256(raw).hexdigest()==pin
        text=raw.decode()
        for p,q in replacements:
            assert text.count(p)==1
            text=text.replace(p,q)
        with (root/new).open("x") as f:
            f.write(text)


if __name__=="__main__":
    adapt(Path(sys.argv[1]))

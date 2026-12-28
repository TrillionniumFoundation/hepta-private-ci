"""Compile the same predictor with fixed input factors and only output SGD."""
from hashlib import sha256
from pathlib import Path
import sys

from signed_build import build,check


def readout():
    original=Path(__file__).with_name("context_train.hepta").read_bytes()
    check(sha256(original).hexdigest()=="5f99628ea078a51b37c5f9061efa0d10bf2d3bdf80187bb52f985c36e28fe1b1",
          "context source")
    raw=original.replace(b"cell_context_cp_v1",b"cell_context_readout_v1")
    a=raw.index(b"block latent(")
    b=raw.index(b"block exceeded()",a)
    raw=raw[:a]+raw[b:]
    raw=raw.replace(b" latent(row_src,row_work,row_x)",b" done()")
    # The output update no longer needs to accumulate a representation gradient.
    a=raw.index(b"block move(",raw.index(b"fn update_row("))
    b=raw.index(b"block exceeded()",a)
    deleted=(b"move_gp:",b"move_partial:",b"move_piece:",b"move_acc:",b"move_put_gp:")
    body=b"".join(line for line in raw[a:b].splitlines(True) if not line.strip().startswith(deleted))
    return raw[:a]+body+raw[b:]


if __name__=="__main__":
    tool,compiler,probe,source,dest=(Path(x).resolve() for x in sys.argv[1:])
    entry=dest.with_suffix(".hepta")
    with entry.open("xb") as f:
        f.write(readout())
    build(tool,compiler,probe,source,dest,entry)

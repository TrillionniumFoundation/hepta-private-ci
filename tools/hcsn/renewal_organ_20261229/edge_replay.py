"""External lexical regression, run with /absolute/path/to/edge_kit. CPU only."""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import sys
import warnings
import numpy as np


def require(ok,label):
    if not ok:
        raise ValueError(label)


def main(folder,source):
    warnings.simplefilter("error",RuntimeWarning)
    sys.path.insert(0,str(folder.resolve()))
    import edge_demo as demo
    demo.verify()
    cell=demo.cell
    require(hasattr(cell,"latent") and Path(cell.__file__).parent==folder.resolve(),"fixed package")
    seal=Path(__file__).resolve().with_name("results")/"seal_snips.json"
    raw=source.read_bytes()
    require(sha256(raw).hexdigest()=="04ad1e3f2121d83c6478f9a4b17d2dbdc21d06d6127f73cb7af835ed733f9855",
            "evaluation split")
    require(sha256(seal.read_bytes()).hexdigest()=="91f7b4581aef198b585ad5459f2f10fbf4f69b0846c0d613175476feeb5b8227","seal")
    lines=raw.decode().splitlines()
    expected=json.loads(seal.read_text())["heads"]["v2"]
    require(len(lines)==len(expected)==13084,"rows")
    with np.load(folder/"stable_clock.npz",allow_pickle=False) as z:
        p={k:z[k] for k in z.files}
    engine=cell.h.CarryNative()
    co,last,order,src=cell.encode(lines,folder,p)
    # The constrained path never accesses text after encode.
    states=demo.process(engine,co)
    y=cell.latent(last,states[:,-1,:,0]/cell.Q,p)
    recovered=cell.decode(y,p)
    labels=cell.route(engine,recovered,order,folder).ravel()
    require(np.array_equal(src*32,recovered) and np.array_equal(labels,expected),"lexical drift")
    return dict(source=sha256(raw).hexdigest(),manifest=sha256((folder/"SHA256SUMS").read_bytes()).hexdigest(),
                baseline=sha256(seal.read_bytes()).hexdigest(),rows=len(labels),symbols=int(src.size),
                labels_changed=0,symbols_changed=0,backend=engine.backend,h_calls=engine.calls,
                state=demo.digest(states),coefficients=demo.digest(co),symbols_digest=demo.digest(recovered),
                training=False,authority=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument('kit',type=Path)
    parser.add_argument('seq_in',type=Path)
    a=parser.parse_args()
    print(json.dumps(main(a.kit,a.seq_in),indent=2,sort_keys=True))

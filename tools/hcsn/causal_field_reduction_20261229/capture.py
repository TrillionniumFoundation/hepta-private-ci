"""One-shot physical captures for synthetic probes. Outputs remain local."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import time

from realization import HERE, PINS, load, PRIMARY, np, digest, check
from reduced import read, bound, inputs
from native import Native


def run(folder):
    records = json.loads((HERE/"WEIGHTS.json").read_bytes())
    result,elapsed = [],{}
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        op = Native(tmp)
        for receipt in records:
            name = receipt["size"]
            m = load(name)
            G,s,planes = read(folder,receipt)
            _,witness,_ = bound(G,planes[PRIMARY])
            x = inputs(m,witness)
            start = time.process_time()
            keys,state = m.run(x,native=op)
            y = m.predict(keys)
            stop = time.process_time()
            del keys,state
            elapsed[name] = stop-start
            with (folder/(name+"-synthetic.npy")).open("xb") as f:
                np.save(f,y,allow_pickle=False)
            check(y.shape==(10,96,7,4) and np.isfinite(y).all(),"heads")
            result.append(dict(name=name,inputs=digest(x),outputs=digest(y)))
            print(name,elapsed[name],file=sys.stderr,flush=True)
    (folder/"physical_times.json").write_text(json.dumps(elapsed,indent=2))
    return dict(records=result,native=op.report)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    print(json.dumps(run(parser.parse_args().folder),indent=2,sort_keys=True,allow_nan=False))

"""Do not bypass a baseline lock. Report independent training differences by layer."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ticket_env import body,need,runtime
from ticket_fit import SEEDS,demonstrate,parameters
from ticket_online import HERE,coactivity,frozen


def compare(api,book):
    buckets = demonstrate(api)
    rows = [r for b in buckets for t in b for r in t]
    original = json.loads((HERE/"ticket_models.json").read_bytes())["64"]
    model,_,lock,_ = parameters(buckets,64)
    same = {key:original[key]==lock[key] for key in lock}
    known = {}
    for k,*v in book["scores"]:
        row = np.unpackbits(np.frombuffer(k.to_bytes(8,"little"),dtype=np.uint8),bitorder="little")
        known[row.tobytes()] = v
    need(len(known)==len(book["scores"]) and book["seeds"]==list(SEEDS),"catalog")
    counts = {}
    for j,seed in enumerate(SEEDS):
        key = "bp"+str(seed)
        score = frozen(model[key],seed)
        levels = {}
        for row,reference in known.items():
            levels[row] = int(score(np.frombuffer(row,np.uint8)[None,:])[0])-reference[j]
        switched,changed = 0,0
        for x,_ in rows:
            prior = np.array([known[z.tobytes()][j] for z in x])
            now = score(x)
            switched += int(prior.argmax()!=now.argmax())
            changed += int(np.count_nonzero(prior!=now))
        counts[seed] = dict(identical=[x==y for x,y in zip(original["bp"][key],lock["bp"][key],strict=True)],
                            catalog_changes=sum(z!=0 for z in levels.values()),
                            max_abs_ticks=max(map(abs,levels.values())),
                            training_ticks_changed=changed,training_choices_changed=switched)
    return dict(numpy=np.__version__,same=same,baseline_accepted=lock==original,
                quantized=counts,catalog=sha256(body(book)).hexdigest(),
                same_pairs=sorted(coactivity(rows))==book["keys"],training=len(rows))


if __name__=="__main__":
    print(body(compare(runtime(sys.argv[1]),json.loads(Path(sys.argv[2]).read_bytes()))).decode())

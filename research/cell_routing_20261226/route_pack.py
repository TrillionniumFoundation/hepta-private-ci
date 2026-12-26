"""Route disjoint synthetic public dialogue aliases, never transferring alias values."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from edit_input import dataset,projected
from prefix import HERE,require
from talk_eval import read
from route_worker import canonical,participants


def assign(groups):
    sizes = Counter(groups)
    order = sorted(sizes,key=lambda i:(-sizes[i],i))
    used = [0]*4
    owner = {}
    for k in order:
        rank = min(range(4),key=lambda i:(used[i],i))
        owner[k] = rank
        used[rank] += sizes[k]
    return [owner[i] for i in groups]


def pack(root):
    files = json.loads((HERE/"talk_sources.json").read_bytes())["objects"]
    indices = {}
    aliases = []
    for spec in files:
        # Only alias equality is used. The grouping key never enters an output.
        v = read(root,spec)["user"]["username"]
        require(type(v) is str and v,"synthetic alias")
        aliases.append(indices.setdefault(v,len(indices)))
    require(len(indices)==10,"partition identity")
    owners = assign(aliases)
    x,y,g,_ = dataset(root)
    features = projected(x,256)
    result = [[] for _ in range(4)]
    for group,r in enumerate(owners):
        episode = []
        for j in np.flatnonzero(g==group):
            z = features[j]
            nz = [[int(t),int(z[t])] for t in np.flatnonzero(z)]
            episode.append([nz,int(y[j])])
        result[r].append(episode)
    return [canonical(rows) for rows in result],[len(set(aliases[j] for j in range(78) if owners[j]==i))
                                                 for i in range(4)]


def main(root,folder):
    folder.mkdir(mode=0o700)
    parts,counts = pack(root)
    ids = [sha256(b).hexdigest() for b in parts]
    run = participants(ids)
    meta = dict(run=run,ids=ids,profiles=counts,peers=[])
    for rank,b in enumerate(parts):
        items = json.loads(b)
        (folder/f"{rank}.bin").write_bytes(b)
        meta["peers"].append(dict(rank=rank,bytes=len(b),dialogs=len(items),
                                  positions=sum(map(len,items)),positive=sum(v for t in items for _,v in t)))
    (folder/"public.json").write_bytes(canonical(meta))
    print(json.dumps(meta,sort_keys=True,indent=2))


if __name__=="__main__":
    main(*(Path(p) for p in sys.argv[1:]))

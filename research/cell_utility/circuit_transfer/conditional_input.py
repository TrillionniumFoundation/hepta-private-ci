"""Prepare the public features for the independent solver, excluding evaluation labels."""
from pathlib import Path
import base64
import json
import sys
import zlib

import numpy as np
import sparse_replay as b


def export(paths):
    data = b.dataset(*paths)
    mask = [0]*712
    labels = [-1]*712
    for bit,ids in data[4].items():
        for i in ids:
            mask[i] |= bit
            labels[i] = int(data[1][i])
    rows = b.ss.encode_inputs(np.vstack((data[0][:712],data[5])))
    # The original validation archive ends with the 60 prior name embeddings.
    # dataset() has already checked archive and payload pins.
    packed = bytearray()
    for file in sorted(paths[2].glob("massive_v_features_*.json")):
        offset,digest,text = json.loads(file.read_bytes())
        b.check(offset==len(packed))
        packed.extend(base64.b64decode(text,validate=True))
    names = np.frombuffer(zlib.decompress(packed),dtype="i1").reshape(-1,63)[-60:].astype("i8")
    names = np.column_stack((names,np.full(60,31,dtype="i8")))
    b.check(len(rows)==9824 and sum(bool(x) for x in mask)==114)
    return dict(z=rows.tolist(),mask=mask,names=names.tolist(),ys=labels)


if __name__=="__main__":
    print(json.dumps(export(list(map(Path,sys.argv[1:]))),separators=(",",":")))

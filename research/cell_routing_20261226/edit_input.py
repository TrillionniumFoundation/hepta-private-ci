"""Project the public ToolTalk inputs before invoking the native affine benchmark."""
import json
from pathlib import Path
import sys
from zlib import crc32

import numpy as np
from scipy.sparse import csr_matrix

from dialogue_data import VOCAB
from prefix import require
from talk_eval import panel
from talk_stream import SEED


def mapping(width):
    require(width in (64,256),"width")
    values = np.array([crc32(("cell-proj-v1/"+str(i)).encode()) for i in range(VOCAB)],np.int64)
    sign = 1-2*(values>>31)
    return csr_matrix((sign,(np.arange(VOCAB),values%width)),shape=(VOCAB,width))


def projected(x,width):
    require(x.shape[1]==VOCAB+1 and np.all(x[:,VOCAB].toarray()==1),"intercept")
    z = (x[:,:VOCAB]@mapping(width)).toarray()
    require(np.max(abs(z))<=8 and np.array_equal(np.rint(z),z),"exact Q24 inputs")
    return z.astype(np.int64)


def dataset(root):
    x,y,g,_ = panel(root,False)
    rng = np.random.default_rng(SEED)
    orders = [rng.permutation(78).tolist() for _ in range(128)]
    return x,y,g,orders


def main(root):
    x,y,g,orders = dataset(root)
    z = [projected(x,width) for width in (64,256)]
    print(json.dumps(dict(y=y.tolist(),g=g.tolist(),orders=orders,x=[a.tolist() for a in z]),
                     separators=(",",":")))


if __name__=="__main__":
    main(Path(sys.argv[1]))

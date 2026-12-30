"""Extract or verify the exact three CTRL tensor pairs without building any large model."""
import argparse
import base64
import json
import math
from pathlib import Path
import zlib

import numpy as np
from tier804 import HERE, edit, require
from trace804 import digest

WIDTHS = {"0.1B": 1024, "0.5B": 2048, "1B": 2560}


def rebuild(d):
    rows = np.arange(d)[:, None]
    cols = np.arange(32)[None, :]
    basis = np.cos((math.pi/d)*(rows+.5)*cols)*math.sqrt(2./d)
    basis[((2*rows+1)*cols) % (2*d) == d] = 0.
    basis[:, 0] = 1./math.sqrt(d)
    matrix, offset = edit()
    weight = ((8./math.sqrt(d))*(matrix@basis.T)).astype("<f4")
    return weight.tobytes(), offset.astype("<f4").tobytes()


def unpack(text, d):
    """Decode one verified payload as read-only FP32 NumPy arrays."""
    wanted = (4*d + 4)*4
    decoder = zlib.decompressobj()
    raw = decoder.decompress(base64.b64decode(text, validate=True), wanted+1)
    require(len(raw) == wanted and decoder.eof and not decoder.unused_data, "invalid tensor length")
    a = np.frombuffer(raw, dtype="<f4")
    return a[:-4].reshape(4,d), a[-4:]


def main(save):
    result = json.loads((HERE/"TIER_RESULTS.json").read_bytes())
    path = HERE / "TIER_CTRL_WEIGHTS.json"
    if save:
        payload = {name:base64.b64encode(zlib.compress(b"".join(rebuild(d)), 9)).decode()
                   for name, d in WIDTHS.items()}
    else:
        payload = json.loads(path.read_bytes())
    for name, d in WIDTHS.items():
        w, b = unpack(payload[name], d)
        target = result["runs"][name]["edited"]
        require(digest(w.tobytes()) == target["heads.CTRL.weight"]["after"], "matrix mismatch")
        require(digest(b.tobytes()) == target["heads.CTRL.bias"]["after"], "offset mismatch")
        print(name, w.shape, b.shape, w.nbytes + b.nbytes)
    if save:
        with path.open("x") as f:
            json.dump(payload, f, indent=2)
            f.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true", help="create a new export from the formulas")
    main(parser.parse_args().save)

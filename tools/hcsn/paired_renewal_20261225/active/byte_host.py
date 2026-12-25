"""Use the *unchanged* T4 training path, adding a frozen suffix replay on the host."""

import sys, hashlib
from pathlib import Path
import torch
import byte_net

SUFFIX = "f1cadea7181c3d1ebfbef82419db5ed1f1dc4db6dbce2ef0ffbeeb810a08df66"


def suffix(path):
    b = Path(path).read_bytes()[-262145:]
    if hashlib.sha256(b).hexdigest() != SUFFIX:
        raise ValueError("suffix")
    t = torch.tensor(list(b))
    return t[:-1].view(-1, 64), t[1:].view(-1, 64)


def main(path):
    last = suffix(path)
    original = byte_net.assess

    def extended(net, panel):
        result = original(net, panel)
        if panel is heldout[0]:
            result["suffix"] = original(net, last)
        return result

    split = byte_net.split
    heldout = []

    def split_once(*args):
        tr, v, t = split(*args)
        heldout.append(t)
        return tr, v, t

    byte_net.assess = extended
    byte_net.split = split_once
    try:
        byte_net.run(byte_net.raw(path), "cpu", seeds=[461, 577, 619])
    finally:
        byte_net.split = split
        byte_net.assess = original


if __name__ == "__main__":
    main(sys.argv[1])

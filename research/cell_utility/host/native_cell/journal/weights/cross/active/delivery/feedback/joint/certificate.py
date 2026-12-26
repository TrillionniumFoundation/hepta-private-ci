"""Exhaust the mixed-radix integer domains, independent of SDK schedules."""
from math import prod
import json

from .codec import CONTROL, ERROR, UPDATE, field, restore


def certificate():
    rows = {}
    for key, shape, start, end in (
            ("joint_delivery", (8, 120, 32, 64, 4), 0, UPDATE << 8),
            ("split_delivery", (8, 120, 32, 64, 1), 0, UPDATE << 8),
            ("joint_receipt", (8, 120, 32, 64, 2, 4), 0, UPDATE << 8),
            ("split_receipt", (8, 120, 32, 64, 2, 1), 0, UPDATE << 8),
            ("update", (4, 120, 4), UPDATE, CONTROL[0] << 8),
            ("confirmed", (4, 120, 4, 2), UPDATE, ERROR[0] << 8)):
        n = prod(shape)
        if start+n > end:
            raise ValueError(key)
        for i in range(n):
            if field(restore(i, shape), shape) != i:
                raise ValueError((key, i))
        rows[key] = dict(states=n, bits=(n-1).bit_length(), first=start, last=start+n-1,
                         bytes=((n-1).bit_length()+7)//8)
    return rows


if __name__ == "__main__":
    print(json.dumps(certificate(), sort_keys=True, separators=(",", ":")))

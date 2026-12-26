"""Reproduce weight files for the test harness only. The lowering path imports no graph."""
from copy import deepcopy
from itertools import product
from hashlib import sha256
import json

from loop_compile import HERE, graphs, design, save, plain, require


def fixture(directory):
    g = graphs()["dedup"]
    lock = json.loads((HERE/"loop_exhaust.json").read_bytes())["dedup"]
    compiled = save(directory,"original",*design(g,"field"))
    require(lock["field"]==compiled,"upstream matrix")
    other = deepcopy(g)
    other["nodes"][2][2] = 0
    save(directory,"alternate",*design(other,"field"))
    arrays = []
    for model in (g,other):
        arrays.append(bytes(plain(model,x) for x in product(range(4),repeat=6)))
    require(sha256(arrays[0]).hexdigest()==lock["actions"] and arrays[0]!=arrays[1],"alternatives")
    return arrays

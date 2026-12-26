"""Two-pass square-loss messages for known acyclic source graphs on one host."""
from collections import deque
import struct

import numpy as np
from scipy.linalg import cho_factor, cho_solve

from laplace import D, Local, describe, require

HEADER = struct.Struct("<4sIBBBBHH")
LOWER = np.tril_indices(D)
NLOWER = len(LOWER[0])
UP, DOWN = 1, 2


def orient(order, graph, rotation):
    pairs, _ = describe(graph, order)
    require(type(rotation) is int and 0 <= rotation < len(order), "root offset")
    edges = {i: [] for i in order}
    for a, b in pairs:
        edges[a].append(b)
        edges[b].append(a)
    parent = {}
    for candidate in order[rotation:]+order[:rotation]:
        if candidate in parent:
            continue
        parent[candidate] = None
        queue = deque([candidate])
        while queue:
            node = queue.popleft()
            for peer in sorted(edges[node]):
                if peer == parent[node]:
                    continue
                require(peer not in parent, "graph contains a cycle")
                parent[peer] = node
                queue.append(peer)
    return parent


def size(direction, classes):
    require(direction in (UP, DOWN) and 1 < classes <= 16, "frame type")
    return HEADER.size+8*(D*classes+(NLOWER if direction == UP else 0))


def header(job, graph, weight, src, dst, direction, classes):
    return HEADER.pack(b"HG01", job, graph, src, dst, direction, weight, classes)


def send(link, stamp, vector, matrix=None):
    lhs = b"" if matrix is None else matrix[LOWER].astype("<f8").tobytes()
    wire = stamp+lhs+vector.astype("<f8").tobytes()
    require(len(wire) == size(UP if matrix is not None else DOWN, vector.shape[1]), "output")
    link.send_bytes(wire)
    return len(wire)


def unpack(wire, stamp, direction, classes):
    require(len(wire) == size(direction, classes) and wire[:HEADER.size] == stamp, "header or size")
    values = np.frombuffer(wire, dtype="<f8", offset=HEADER.size)
    require(np.isfinite(values).all(), "finite update")
    vector = values[-D*classes:].reshape(D, classes)
    matrix = None
    if direction == UP:
        matrix = np.zeros((D, D))
        matrix[LOWER] = values[:NLOWER]
        matrix[(LOWER[1], LOWER[0])] = values[:NLOWER]
    return vector, matrix


def receive(link, stamp, direction, classes):
    expected = size(direction, classes)
    require(link.poll(30), "missing message")
    wire = link.recv_bytes(maxlength=expected)
    return unpack(wire, stamp, direction, classes), len(wire)


def node(owner, raw, links, spec):
    job, order, graph, weight, rotation = spec
    parents = orient(order, graph, rotation)
    parent = parents[owner]
    children = sorted(i for i in order if parents[i] == owner)
    degree = len(children)+int(parent is not None)
    local = Local.from_raw(raw)
    a, b = local.a, local.b
    classes = b.shape[1]
    a.flat[::D+1] += weight*degree
    sent = received = 0
    def tag(src, dst, direction):
        return header(job, graph, weight, src, dst, direction, classes)
    for child in children:
        (h, m), count = receive(links[child], tag(child, owner, UP), UP, classes)
        a -= m
        b += h
        received += count
    factor = cho_factor(a, check_finite=True)
    if parent is not None:
        joint = cho_solve(factor, np.column_stack((weight*weight*np.eye(D), weight*b)))
        sent += send(links[parent], tag(owner, parent, UP), joint[:, D:], joint[:, :D])
        (other, _), count = receive(links[parent], tag(parent, owner, DOWN), DOWN, classes)
        received += count
        b += weight*other
    value = cho_solve(factor, b)
    for child in children:
        sent += send(links[child], tag(owner, child, DOWN), value)
    return value, sent, received


def worker(owner, control, links, inputs):
    """Driver and edges are private multiprocessing pipes from this test harness."""
    try:
        control.send(("ready", owner))
        while True:
            msg = control.recv()
            if msg is None:
                return
            case, spec = msg
            require(owner in spec[1] and case in inputs, "inactive endpoint")
            control.send((spec[0], *node(owner, inputs[case], links, spec)))
    except BaseException as exc:
        control.send(("error", type(exc).__name__, str(exc)))
        raise
    finally:
        for conn in links.values():
            conn.close()
        control.close()

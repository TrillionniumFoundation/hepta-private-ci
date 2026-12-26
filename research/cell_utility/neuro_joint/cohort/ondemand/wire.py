"""Serialize every request and reply. The in-process relay has its own cold cache."""
from dataclasses import dataclass
from io import BytesIO
from struct import Struct

import numpy as np

from ..samples import check

REQUEST, REPLY = Struct("<IHH"), Struct("<IHHI")
VERSION, PING, GUIDE, MODEL = 1, 0, 1, 2
WIDTH, TASKS, NODES = 321, 4, 15
MODEL_SIZE, GUIDE_SIZE = 8*WIDTH*TASKS, 8*NODES*TASKS
BASE = REQUEST.size + REPLY.size
LOCAL = NODES


def limit(budget):
    return BASE + budget*(MODEL_SIZE+BASE) + (budget > 1)*(GUIDE_SIZE+BASE)


def kind(op, index):
    if op == MODEL and 0 <= index < NODES:
        return WIDTH, TASKS
    if op == GUIDE and index == 0:
        return NODES, TASKS
    if op == PING and index == 0:
        return ()
    raise ValueError("unknown message")


def packet(op, index):
    kind(op, index)
    return REQUEST.pack(VERSION, op, index)


def decode(req, answer):
    if len(answer) < REPLY.size:
        return None
    version, op, index, n = REPLY.unpack_from(answer)
    if (version, op, index) != REQUEST.unpack(req) or version != VERSION:
        return None
    shape = kind(op, index)
    size = 0 if not shape else 8*shape[0]*shape[1]
    if n != size or len(answer) != REPLY.size+size:
        return None
    if not shape:
        return True
    value = np.frombuffer(answer, dtype="<f8", offset=REPLY.size).reshape(shape)
    return value if np.isfinite(value).all() else None


def origin(models, profiles):
    """Only the service has the complete table. It handles one serialized request at a time."""
    check(models.shape == (NODES, WIDTH, TASKS) and profiles.shape == (NODES, TASKS), "origin")
    data = {packet(PING, 0): b"", packet(GUIDE, 0): profiles.astype("<f8").tobytes()}
    for index, v in enumerate(models):
        data[packet(MODEL, index)] = v.astype("<f8").tobytes()

    def answer(req):
        version, op, index = REQUEST.unpack(req)
        body = data[req]
        return REPLY.pack(version, op, index, len(body))+body
    return answer


@dataclass
class Link:
    service: object
    uploaded: int = 0
    downloaded: int = 0
    messages: int = 0

    def transfer(self, req, cut=False):
        tx = BytesIO()
        self.uploaded += tx.write(req)
        msg = self.service(tx.getvalue())
        if cut:
            if len(msg) == REPLY.size:
                msg = msg[:REPLY.size//2]
            else:
                msg = msg[:REPLY.size+(len(msg)-REPLY.size)//2]
        rx = BytesIO()
        self.downloaded += rx.write(msg)
        self.messages += 1
        return rx.getvalue()

    @property
    def size(self):
        return self.uploaded+self.downloaded


class Relay:
    def __init__(self, upstream):
        self.upstream = upstream
        self.cache = {}

    def __call__(self, req):
        if req in self.cache:
            return self.cache[req]
        answer = self.upstream.transfer(req)
        if REQUEST.unpack(req)[1] != PING and decode(req, answer) is not None:
            self.cache[req] = answer
        return answer


class Client:
    def __init__(self, link, cache=None):
        self.link = link
        self.cache = {} if cache is None else dict(cache)
        self.requests = []
        self.hits = 0
        self.faults = 0

    def take(self, op, index=0, cut=False):
        req = packet(op, index)
        self.requests.append((op, index))
        if req in self.cache:
            self.hits += 1
            return decode(req, self.cache[req])
        answer = self.link.transfer(req, cut)
        result = decode(req, answer)
        if result is None:
            self.faults += 1
        elif op != PING:
            self.cache[req] = answer
        return result


def transfer_plan(calls, link, retained=None):
    """Replay only logical requests, activating each entry at the original acquisition time."""
    client = Client(link, retained)
    for op, i in calls:
        check(client.take(op, i) is not None, "repeat delivery")
    return client

"""Complete tensor-word graphs, content-addressed bytes, and durable ACKs.

This new small encoder format is not the historical research frame format.
Every independent tensor snapshot reads its bytes through fresh_tensor_words.
Only identical immutable byte strings share content; graphs retain dtype,
shape, stride, original device and the exact binary64 words of scalar floats.
"""
import hashlib
from pathlib import Path
import struct

from gpu_io import canonical, checked, descriptor, need, parse, path, stable, write, sync_directory_chain

RAW_CAP = 88 << 20
META_CAP = 8 << 20
MAX_RECORDS = 512
MAX_NODES = 100000
NAMESPACE_SYNC = "file-fsync-readback-parent-fsync-root-chain-v1"


class ReturnStore:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, parents=False, exist_ok=False)
        sync_directory_chain(self.root)
        self.raw_bytes = self.metadata_bytes = self.nodes = 0
        self.content = {}
        self.records = []
        self.closed = False
        self.failed = False
        self.pending = None

    def reserve(self, maximum_new_bytes):
        need(not self.closed and not self.failed, "Open healthy return store")
        need(type(maximum_new_bytes) is int and maximum_new_bytes >= 0
             and self.raw_bytes + maximum_new_bytes <= RAW_CAP,
             "Before-call complete return reservation")

    def _pack(self, value, depth=0):
        self.nodes += 1
        need(depth <= 64 and self.nodes <= MAX_NODES, "Bounded full return graph")
        typ = type(value)
        if value is None:
            return ["none"]
        if typ is bool:
            return ["bool", value]
        if typ is int:
            need(value.bit_length() <= 4096, "Bounded integer return")
            return ["int", str(value)]
        if typ is float:
            return ["f64", struct.pack("<d", value).hex()]
        if typ is str:
            return ["str", value]
        if typ is bytes:
            sha = hashlib.sha256(value).hexdigest()
            if sha not in self.content:
                need(self.raw_bytes + len(value) <= RAW_CAP, "Returned byte domain exceeded; prefix retained")
                name = "values/" + sha + ".raw"
                write(path(self.root, name), value)
                self.content[sha] = {"name": name, **descriptor(value)}
                self.raw_bytes += len(value)
            else:
                need(checked(path(self.root, self.content[sha]["name"]), self.content[sha], RAW_CAP) == value,
                     "Current tensor bytes equal immutable stored content")
            return ["bytes", self.content[sha]]
        if typ in (list, tuple):
            return ["tuple" if typ is tuple else "list", [self._pack(x, depth + 1) for x in value]]
        if typ is dict:
            return ["dict", [[self._pack(k, depth + 1), self._pack(v, depth + 1)] for k, v in value.items()]]
        raise TypeError("Unregistered encoder return: " + typ.__module__ + "." + typ.__qualname__)

    def capture(self, label, value):
        need(not self.closed and not self.failed and type(label) is str
             and 0 < len(label) <= 128 and len(self.records) < MAX_RECORDS,
             "Capture admission")
        self.pending = {"sequence": len(self.records) + 1, "label": label}
        try:
            self.nodes = 0
            graph = self._pack(value)
            raw = canonical({"schema": "ndu.gpu-encoder.full-return.v1",
                             **self.pending, "value": graph, "nodes": self.nodes})
            need(self.metadata_bytes + len(raw) <= META_CAP, "Complete graph metadata cap")
            name = "records/%06d.json" % self.pending["sequence"]
            write(path(self.root, name), raw)
            # All referenced data and this complete graph are read back before
            # ACK. An exception leaves failed/pending and never an ACK.
            actual = decode_graph(graph, self.root)
            need(equal_words(value, actual), "Full graph readback exact words")
            row = {**self.pending, "name": name, **descriptor(raw), "durable": True,
                   "namespace_synced": True}
            self.records.append(row)
            self.metadata_bytes += len(raw)
            self.pending = None
            return row
        except BaseException:
            self.failed = True
            raise

    def event(self, label, value):
        return self.capture(label, value)

    def close(self, success):
        need(not self.closed, "One close")
        self.closed = True
        report = {"schema": "ndu.gpu-encoder.return-close.v1",
                  "success": success is True and not self.failed and self.pending is None,
                  "failed": self.failed, "pending": self.pending,
                  "namespace_sync_contract": NAMESPACE_SYNC,
                  "records": self.records, "content": list(self.content.values()),
                  "raw_bytes": self.raw_bytes, "metadata_bytes": self.metadata_bytes}
        try:
            write(self.root / "CLOSE.json", canonical(report))
        except BaseException as exc:
            self.failed = True
            # An existing CLOSE file is not a returned close ACK. Keep a best-
            # effort failure marker, and always propagate the original failure.
            # Consumers must also require actual normal/PROCESS success.
            try:
                write(self.root / "CLOSE_FAILURE.json", canonical({"type": type(exc).__name__,
                    "message": str(exc), "close_returned": False, "success_claimed": False}))
            except BaseException:
                pass
            raise
        return report


def decode_graph(graph, root, state=None, depth=0):
    if state is None:
        state = {"nodes": 0}
    state["nodes"] += 1
    need(state["nodes"] <= MAX_NODES and depth <= 64 and type(graph) is list and graph,
         "Bounded typed graph readback")
    kind = graph[0]
    if kind == "none":
        need(len(graph) == 1, "None descriptor")
        return None
    need(len(graph) == 2, "Descriptor arity")
    value = graph[1]
    if kind == "bool":
        need(type(value) is bool, "Boolean descriptor")
        return value
    if kind == "int":
        need(type(value) is str and len(value) <= 1235, "Integer spelling")
        result = int(value)
        need(str(result) == value and result.bit_length() <= 4096, "Canonical integer")
        return result
    if kind == "f64":
        need(type(value) is str and len(value) == 16, "F64 word")
        return struct.unpack("<d", bytes.fromhex(value))[0]
    if kind == "str":
        need(type(value) is str, "String descriptor")
        return value
    if kind == "bytes":
        need(type(value) is dict and set(value) == {"name", "bytes", "sha256"}
             and value["name"] == "values/" + value["sha256"] + ".raw", "Content reference")
        return checked(path(root, value["name"]), value, RAW_CAP)
    if kind in ("list", "tuple"):
        need(type(value) is list, "Sequence descriptor")
        result = [decode_graph(x, root, state, depth + 1) for x in value]
        return tuple(result) if kind == "tuple" else result
    if kind == "dict":
        result = {}
        for item in value:
            need(type(item) is list and len(item) == 2, "Mapping pair")
            key = decode_graph(item[0], root, state, depth + 1)
            need(type(key) in (str, int) and key not in result, "Distinct primitive mapping key")
            result[key] = decode_graph(item[1], root, state, depth + 1)
        return result
    raise ValueError("Unknown typed graph kind")


def equal_words(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is float:
        return struct.pack("<d", a) == struct.pack("<d", b)
    if type(a) in (list, tuple):
        return len(a) == len(b) and all(equal_words(x, y) for x, y in zip(a, b))
    if type(a) is dict:
        return list(a) == list(b) and all(equal_words(a[k], b[k]) for k in a)
    return a == b


def read_closed(root):
    root = Path(root)
    need(not (root / "CLOSE_FAILURE.json").exists(), "No observed close finalization failure")
    close = parse(stable(root / "CLOSE.json", META_CAP))
    need(close['schema']=='ndu.gpu-encoder.return-close.v1'
         and close["success"] is True and close["failed"] is False and close["pending"] is None
         and close.get("namespace_sync_contract") == NAMESPACE_SYNC,
         "Only successful complete local close")
    need(len(close['records'])<=MAX_RECORDS and len({r['name'] for r in close['records']})==len(close['records']),
         'Bounded distinct graph records')
    metadata_bytes=0
    for sequence, row in enumerate(close["records"], 1):
        need(row["sequence"] == sequence and row["durable"] is True and row.get("namespace_synced") is True
             and row['name']=='records/%06d.json'%sequence, "Complete capture sequence")
        raw=checked(path(root,row['name']),row,META_CAP);metadata_bytes+=len(raw)
        value = parse(raw)
        need(value['schema']=='ndu.gpu-encoder.full-return.v1'
             and value["sequence"] == sequence and value["label"] == row["label"], "Record identity")
        decode_graph(value["value"], root)
    need(len({r['name'] for r in close['content']})==len(close['content']), 'Unique content index')
    raw_bytes=0
    for row in close["content"]:
        need(row['name']=='values/'+row['sha256']+'.raw','Canonical indexed content')
        raw_bytes+=len(checked(path(root,row['name']),row,RAW_CAP))
    need(raw_bytes==close['raw_bytes']<=RAW_CAP and metadata_bytes==close['metadata_bytes']<=META_CAP,
         'All stored byte accounting')
    need({p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
         =={'CLOSE.json'}|{r['name'] for r in close['records']}|{r['name'] for r in close['content']},
         'Complete immutable return directory')
    return {"records": len(close["records"]), "content": len(close["content"]),
            "raw_bytes": close["raw_bytes"], "metadata_bytes": close["metadata_bytes"],
            "all_graphs_and_bytes_read": True}

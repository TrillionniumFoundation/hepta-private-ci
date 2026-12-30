"""Bounded evidence and source checks; standard library only."""
import hashlib
import json
import os
from pathlib import Path
import time

EXPECTED = dict(root_entries=6, root_completed=6, linear_entries=96,
                dense_macs=1830400, cell_updates=6400, returned_tensor_bytes=30688)
PARAMETERS = 37212
INTERNAL_SECONDS = 120.
PACKAGE = "tools.hcsn.direct_stem_20261227.compatibility_qualification_v1"


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def bounded(path, limit=4 << 20):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise ValueError("bounded regular input required")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("input exceeded bound")
    return data


def pinned_json(path, sha, limit=4 << 20):
    data = bounded(path, limit)
    if digest(data) != sha:
        raise ValueError("input identity mismatch: " + str(path))
    return json.loads(data)


class Evidence:
    def __init__(self, directory, started):
        self.root = Path(directory)
        self.started = started
        self.live = {}
        self.rows = []
        self.artifacts = []
        self.input_reads = []
        self.observations = 0

    def remaining(self):
        left = INTERNAL_SECONDS - (time.monotonic() - self.started)
        if left <= 0:
            raise TimeoutError("internal qualification deadline")
        return left

    def put(self, name, data):
        if len(data) > 4 << 20:
            raise ValueError("evidence member exceeds 4 MiB")
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        row = dict(path=str(path.relative_to(self.root)), bytes=len(data), sha256=digest(data))
        self.artifacts.append(row)
        return row

    def json(self, name, value):
        return self.put(name, canonical(value))

    def event(self, name, value):
        row = dict(index=len(self.rows), name=name, value=value)
        self.rows.append(row)
        with (self.root / "EVENTS.jsonl").open("ab") as stream:
            stream.write(canonical(row))
            stream.flush()
            os.fsync(stream.fileno())
        return row

    def arrays(self, name, values):
        import io
        import numpy as np
        arrays = {key: np.ascontiguousarray(value) for key, value in values.items()}
        if (sum(x.nbytes for x in arrays.values()) > 2 << 20 or
                any(x.dtype.hasobject for x in arrays.values())):
            raise ValueError("array evidence type/size")
        output = io.BytesIO()
        np.savez(output, **arrays)
        return self.put("private/" + name, output.getvalue())

    def state(self):
        return dict(events=len(self.rows),
                    event_counts={name: sum(row["name"] == name for row in self.rows)
                                  for name in sorted({row["name"] for row in self.rows})},
                    artifacts=list(self.artifacts),
                    input_reads=list(self.input_reads), observations=self.observations,
                    live=self.live)

    def read_array(self, path, sha, label, shape):
        import io
        import numpy as np
        data = bounded(path)
        if digest(data) != sha:
            raise ValueError("array input identity")
        with np.load(io.BytesIO(data), allow_pickle=False) as z:
            if z.files != ["values"]:
                raise ValueError("array input members")
            value = z["values"].copy()
        if value.dtype != np.dtype("<f4") or value.shape != tuple(shape):
            raise ValueError("array input shape/dtype")
        self.input_reads.append(dict(label=label, bytes=len(data), sha256=digest(data)))
        return value

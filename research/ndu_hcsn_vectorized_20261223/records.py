"""Canonical full traces, elementwise checks and lossless content-addressed arrays."""
import hashlib
import json
import zipfile
import numpy as np


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def header(dtype, shape):
    return json.dumps(dict(dtype=dtype, shape=list(shape)), sort_keys=True,
                      separators=(",", ":")).encode()+b"\n"


class ArrayStore:
    def __init__(self, path):
        self.path, self.objects, self.cases = path, {}, {}
        self.archive = zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED, compresslevel=6)

    def add(self, value, base=None):
        a = np.ascontiguousarray(value)
        if a.dtype.hasobject:
            raise ValueError("Object arrays are forbidden")
        raw, dtype, shape = a.tobytes(), a.dtype.str, a.shape
        identity = sha(header(dtype, shape)+raw)
        if identity not in self.objects:
            encoding, payload, base_id = "raw", raw, None
            if base is not None:
                other, base_id = base
                other = np.ascontiguousarray(other)
                if other.dtype == a.dtype and other.shape == a.shape:
                    payload = np.bitwise_xor(a.view(np.uint8), other.view(np.uint8)).tobytes()
                    encoding = "xor"
                else:
                    base_id = None
            member = "objects/"+identity+".bin"
            self.archive.writestr(member, payload)
            self.objects[identity] = dict(dtype=dtype, shape=list(shape), encoding=encoding,
                base=base_id, member=member, payload_sha256=sha(payload), raw_sha256=sha(raw))
        return identity

    def pair(self, case, reference, candidate):
        if case in self.cases:
            raise ValueError("Duplicate logical array case")
        result = {}
        for name in sorted(set(reference) | set(candidate)):
            entry = {}
            if name in reference:
                entry["reference"] = self.add(reference[name])
            if name in candidate:
                base = (reference[name], entry["reference"]) if name in reference else None
                entry["candidate"] = self.add(candidate[name], base)
            result[name] = entry
        self.cases[case] = result

    def close(self):
        self.archive.writestr("INDEX.json", json.dumps(dict(objects=self.objects, cases=self.cases),
                                                      sort_keys=True, indent=2)+"\n")
        self.archive.close()
        return verify_store(self.path)


def decode_object(archive, objects, identity, cache):
    if identity in cache:
        return cache[identity]
    item = objects[identity]
    payload = archive.read(item["member"])
    if sha(payload) != item["payload_sha256"]:
        raise ValueError("Array payload digest differs")
    if item["encoding"] == "xor":
        base = decode_object(archive, objects, item["base"], cache)
        if len(base) != len(payload):
            raise ValueError("XOR base byte length differs")
        raw = np.bitwise_xor(np.frombuffer(payload, np.uint8), np.frombuffer(base, np.uint8)).tobytes()
    elif item["encoding"] == "raw":
        raw = payload
    else:
        raise ValueError("Unknown lossless encoding")
    expected = int(np.prod(item["shape"], dtype=np.int64))*np.dtype(item["dtype"]).itemsize
    if (len(raw) != expected or sha(raw) != item["raw_sha256"]
            or sha(header(item["dtype"], item["shape"])+raw) != identity):
        raise ValueError("Reconstructed array identity differs")
    cache[identity] = raw
    return raw


def verify_store(path):
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError("Array ZIP CRC failed")
        index, cache = json.loads(archive.read("INDEX.json")), {}
        if set(archive.namelist()) != {v["member"] for v in index["objects"].values()} | {"INDEX.json"}:
            raise ValueError("Array ZIP member set differs")
        for identity in index["objects"]:
            decode_object(archive, index["objects"], identity, cache)
        for case in index["cases"].values():
            if any(identity not in cache for field in case.values() for identity in field.values()):
                raise ValueError("Logical case references a missing array")
    return dict(passed=True, object_count=len(cache), logical_case_count=len(index["cases"]),
                reconstructed_unique_bytes=sum(map(len, cache.values())))


def compare_arrays(reference, candidate, tolerances):
    result = {}
    if set(reference) != set(candidate):
        return dict(passed=False, field_sets_differ=True)
    for name, a in reference.items():
        b = candidate[name]
        tolerance = tolerances["decoded" if name in ("first", "hidden", "latent", "probabilities", "image") else "trace"]
        if a.shape != b.shape or a.dtype != b.dtype or not np.isfinite(a).all() or not np.isfinite(b).all():
            result[name] = dict(passed=False, reason="shape_dtype_or_finite", reference_shape=list(a.shape), candidate_shape=list(b.shape))
            continue
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            difference = np.abs(a-b)
            allowed = tolerance["atol"]+tolerance["rtol"]*np.abs(a)
            absolute = float(np.max(difference, initial=0))
            ratio = float(np.max(difference/allowed, initial=0))
        passed = bool(np.all(difference <= allowed))
        result[name] = dict(passed=passed, max_absolute=absolute if np.isfinite(absolute) else None,
            max_tolerance_ratio=ratio if np.isfinite(ratio) else None,
            unequal_values=int(np.count_nonzero(a != b)), reference_sha256=sha(a.tobytes()),
            candidate_sha256=sha(b.tobytes()), elements=int(a.size))
    return dict(passed=all(v["passed"] for v in result.values()), fields=result)


def scalar_trace_arrays(traces):
    n, length = len(traces), len(traces[0].inputs)
    result = dict(states=np.empty((length+1, n, 2, 4, 2)),
        margins=np.empty((length, n, 2, 4)), channels=np.empty((length, n, 2, 4, 2)),
        channel_slopes=np.empty((length, n, 2, 4, 2)), inputs=np.empty((length, n, 1)),
        message_0=np.empty((length, n, 1)), message_1=np.empty((length, n, 4)),
        drives=np.empty((length, n, 2, 4)), stage_states=np.empty((length, 2, 2, 4, n, 4, 2)),
        stage_rhs=np.empty((length, 2, 2, 4, n, 4, 2)),
        stage_x_slopes=np.empty((length, 2, 2, 4, n, 4)))
    for row, trace in enumerate(traces):
        result["states"][:, row] = np.stack(trace.states, axis=1)
        result["margins"][:, row] = np.stack(trace.layer_margins, axis=1)
        result["channels"][:, row] = np.stack(trace.layer_channels, axis=1)
        result["channel_slopes"][:, row] = np.stack(trace.channel_slopes, axis=1)
        result["inputs"][:, row] = trace.inputs
        for t, layers in enumerate(trace.steps):
            for layer, record in enumerate(layers):
                result[f"message_{layer}"][t, row] = record.message
                result["drives"][t, row, layer] = record.drive
                for name in ("stage_states", "stage_rhs", "stage_x_slopes"):
                    result[name][t, layer, :, :, row] = getattr(record, name)
    return result


def array_trace_arrays(trace):
    return dict(states=trace.states, margins=trace.layer_margins, channels=trace.layer_channels,
        channel_slopes=trace.channel_slopes, inputs=trace.inputs, message_0=trace.messages[0],
        message_1=trace.messages[1], drives=trace.drives, stage_states=trace.stage_states,
        stage_rhs=trace.stage_rhs, stage_x_slopes=trace.stage_x_slopes)


def batch_arrays(batch, scalar):
    result = scalar_trace_arrays(batch.traces) if scalar else array_trace_arrays(batch.trace)
    result.update({name: getattr(batch, name) for name in
                   ("x", "first", "hidden", "latent", "probabilities", "image")})
    return result


def immutable_arrays(arrays):
    failures = []
    for index, a in enumerate(arrays):
        if a.flags.writeable:
            failures.append([index, "already_writeable"])
            continue
        try:
            a.setflags(write=True)
        except ValueError:
            pass
        else:
            failures.append([index, "write_flag_enabled"])
            a.setflags(write=False)
        if a.size:
            try:
                a.flat[0] = a.flat[0]
            except ValueError:
                pass
            else:
                failures.append([index, "assignment_succeeded"])
    return dict(passed=not failures, arrays_checked=len(arrays), failures=failures)


def returned_arrays(batch, scalar):
    result = [getattr(batch, name) for name in ("x", "first", "hidden", "latent", "probabilities", "image")]
    result += list(batch.weights.values())+list(batch.body.values())
    if not scalar:
        return result+list(array_trace_arrays(batch.trace).values())+list(batch.trace.parameters.values())
    for trace in batch.traces:
        result += [trace.inputs, *trace.parameters.values(), *trace.states, *trace.layer_margins,
                   *trace.layer_channels, *trace.channel_slopes]
        for layers in trace.steps:
            for item in layers:
                result += [item.message, item.drive, item.stage_states, item.stage_rhs, item.stage_x_slopes]
    return result

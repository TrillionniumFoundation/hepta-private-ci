"""Non-mutating hooks on the already-budgeted original forward calls.

Hooks return None, never assign a tensor, never call a module, and only copy
detached CPU observations. All hook time is inside the same original call.
"""
import hashlib
import os
import resource
from pathlib import Path

from cache_contract import BATCHES, HIDDEN_BYTES, LABEL_BYTES, LIMITS, ROWS, WIDTH, check_clock
from cache_compare import TRACE_SITES, pair_digest
from rog_runtime_common import read_regular, require, write_new


class TraceCapture:
    def __init__(self, root, x, y, runner, np, started_ns):
        self.root, self.x, self.y, self.runner, self.np = root, x, y, runner, np
        self.started_ns = started_ns
        self.attempts = self.completed = 0
        self.batches, self.current, self.handles, self.streams = [], [], [], {}
        self.partial_traces = []
        self.numeric_retained_peak = 0
        require(x.shape == y.shape == (100, 8, 64) and str(x.dtype) == str(y.dtype) == "int64",
                "frozen train window dimensions")
        write_new(root / "labels.i64", y.reshape(BATCHES, ROWS).tobytes(order="C"))

    def check(self, phase):
        check_clock(self.started_ns)
        require(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
                <= LIMITS["polled_process_rss_bytes"], "observed process peak RSS exceeded")
        if phase == "seed_2941/train-hidden":
            require(self.attempts == self.completed and self.attempts < BATCHES,
                    "fixed original forward count exceeded or incomplete")
            self.attempts += 1
            self.current = []

    def _append(self, name, raw, maximum):
        stream = self.streams.get(name)
        if stream is None:
            stream = (self.root / name).open("xb")
            self.streams[name] = stream
        require(stream.tell() + len(raw) <= maximum, "raw tensor artifact size bound")
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

    def observe(self, site, tensor):
        self.check("trace-copy")
        require(self.attempts == self.completed + 1 and len(self.current) < len(TRACE_SITES)
                and TRACE_SITES[len(self.current)] == site, "unexpected trace invocation order")
        require(str(tensor.dtype) == "torch.float32" and list(tensor.shape) == [8, 64, 32]
                and tensor.device.type == "cpu", "actual intermediate dtype/device/shape")
        array = tensor.detach().cpu().contiguous().numpy()
        require(str(array.dtype) == "float32" and self.np.isfinite(array).all(),
                "nonfinite or wrong intermediate observation")
        raw = array.tobytes(order="C")
        require(len(raw) == HIDDEN_BYTES, "intermediate byte count")
        self.current.append({"site": site, "dtype": str(array.dtype), "shape": list(array.shape),
                             "sha256": hashlib.sha256(raw).hexdigest()})
        if self.completed == 0:
            self._append("trace-first.f32", raw, len(TRACE_SITES) * HIDDEN_BYTES)
        return None

    def finish(self, _module, _inputs, output):
        self.check("hidden-copy")
        require(len(self.current) == len(TRACE_SITES), "missing observed module sites")
        tensor = output["hidden"]
        require(str(tensor.dtype) == "torch.float32" and list(tensor.shape) == [8, 64, 32]
                and tensor.device.type == "cpu", "actual hidden dtype/device/shape")
        array = tensor.detach().cpu().contiguous().numpy().reshape(ROWS, WIDTH)
        require(self.np.isfinite(array).all(), "nonfinite hidden observation")
        raw = array.tobytes(order="C")
        index = self.completed
        labels = self.y[index].reshape(ROWS).tobytes(order="C")
        require(len(raw) == HIDDEN_BYTES and len(labels) == LABEL_BYTES, "actual raw sizes")
        require(hashlib.sha256(raw).hexdigest() == self.current[-1]["sha256"],
                "last observed block does not equal returned hidden")
        self._append("hidden-%03d.f32" % (index // 50), raw, 50 * HIDDEN_BYTES)
        self.batches.append({"batch_index": index, "hidden_dtype": str(array.dtype),
            "hidden_shape": list(array.shape), "labels_dtype": str(self.y.dtype), "labels_shape": [ROWS],
            "hidden_sha256": hashlib.sha256(raw).hexdigest(),
            "labels_sha256": hashlib.sha256(labels).hexdigest(), "pair_sha256": pair_digest(raw, labels),
            "input_pair_sha256": self.runner.array_digest(self.x[index], self.y[index]),
            "traces": list(self.current)})
        self.completed += 1
        self.current = []
        # Original cache plus observed input arrays and at most three copied batch buffers.
        self.numeric_retained_peak = max(self.numeric_retained_peak,
            self.completed * (HIDDEN_BYTES + LABEL_BYTES) + self.x.nbytes + self.y.nbytes
            + 3 * HIDDEN_BYTES + LABEL_BYTES)
        require(self.numeric_retained_peak <= LIMITS["accounted_numeric_bytes"],
                "explicitly accounted observation/cache array bound")
        return None

    def attach(self, model):
        self.handles.append(model.embedding.register_forward_hook(
            lambda _m, _i, out: self.observe("embedding.output", out)))
        for index, block in enumerate(model.blocks):
            prefix = "blocks." + str(index) + "."
            self.handles.append(block.drive.register_forward_pre_hook(
                lambda _m, args, p=prefix: self.observe(p + "drive.input", args[0])))
            for name in ("drive", "time", "gate"):
                self.handles.append(getattr(block, name).register_forward_hook(
                    lambda _m, _i, out, p=prefix, n=name: self.observe(p + n + ".output", out)))
            self.handles.append(block.out.register_forward_pre_hook(
                lambda _m, args, p=prefix: self.observe(p + "out.input", args[0])))
            self.handles.append(block.out.register_forward_hook(
                lambda _m, _i, out, p=prefix: self.observe(p + "out.output", out)))
            self.handles.append(block.register_forward_hook(
                lambda _m, _i, out, p=prefix: self.observe(p + "block.output", out[0])))
        self.handles.append(model.register_forward_hook(self.finish))

    def close(self):
        self.partial_traces = list(self.current)
        errors = []
        for handle in self.handles:
            try:
                handle.remove()
            except BaseException as error:
                errors.append(repr(error))
        for stream in self.streams.values():
            try:
                stream.flush()
                os.fsync(stream.fileno())
                stream.close()
            except BaseException as error:
                errors.append(repr(error))
        require(not errors, "trace cleanup errors: " + repr(errors))

    def raw_files(self):
        result = {}
        for name in ("labels.i64", "hidden-000.f32", "hidden-001.f32", "trace-first.f32"):
            path = self.root / name
            if path.exists():
                _, result[name] = read_regular(path, 4 << 20, retain=False)
        return result

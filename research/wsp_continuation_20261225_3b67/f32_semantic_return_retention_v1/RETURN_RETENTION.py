"""Persist bounded returned words before the caller validates their contents."""
import hashlib
import json
import os
from pathlib import Path


def _json(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def _pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class ReturnPrefix:
    """One fresh directory; complete means retained, never semantically accepted."""

    def __init__(self, root, identity, *, max_calls=72, max_return_bytes=65536):
        self.root = Path(root)
        if (not self.root.is_absolute() or self.root.parent.resolve(strict=True) != self.root.parent
                or type(max_calls) is not int or not 1 <= max_calls <= 72
                or type(max_return_bytes) is not int or not 1 <= max_return_bytes <= 65536):
            raise ValueError("bounded fresh return-prefix admission")
        binding = _json({"schema": "hepta.head-return-prefix.v1", "identity": identity,
                         "max_calls": max_calls, "max_return_bytes": max_return_bytes,
                         "complete_means": "raw return retained before semantic validation"})
        if len(binding) > 16384:
            raise ValueError("bounded return-prefix identity")
        self.max_calls = max_calls
        self.max_return_bytes = max_return_bytes
        self.started = 0
        self.returned = 0
        self.completed = []
        self.last_failure = None
        self.root.mkdir(mode=0o700, exist_ok=False)
        self.run = self._put("RUN.json", binding)

    def _put(self, name, raw):
        fd = os.open(self.root / name,
                     os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        directory = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        return {"name": name, **_pin(raw)}

    def _failure(self, stem, stage, error):
        try:
            message = str(error)
        except BaseException:
            message = "<exception message unavailable>"
        failure = {"stage": stage, "error_type": type(error).__name__,
                   "error": message[:4096], "operator_started": self.started,
                   "operator_returned": self.returned, "error_recorded": False}
        self.last_failure = failure
        try:
            self._put(stem + ".failure.json", _json({**failure, "error_recorded": True}))
            failure["error_recorded"] = True
        except BaseException as secondary:
            failure["error_record_error_type"] = type(secondary).__name__

    def call(self, index, input_identity, operation, capture):
        if (self.last_failure is not None or type(index) is not int
                or index != self.started or index >= self.max_calls):
            raise ValueError("strict return-prefix index")
        request = _json({"index": index, "input": input_identity, "run": self.run})
        if len(request) > 16384:
            raise ValueError("bounded input identity")
        stem = "HEAD_" + format(index, "04d")
        intent = self._put(stem + ".intent.json", request)
        self.started += 1
        try:
            value = operation()
        except BaseException as error:
            self._failure(stem, "operator_did_not_return", error)
            raise
        self.returned += 1
        try:
            observed = self._put(stem + ".returned.json",
                                 _json({"index": index, "intent": intent,
                                        "operator_returned": True}))
            captured = capture(value)
            raw = captured["raw"]
            if type(raw) is not bytes or len(raw) > self.max_return_bytes:
                raise ValueError("bounded byte capture; current return not complete")
            raw_pin = self._put(stem + ".raw", raw)
            metadata = _json({"index": index, "intent": intent, "returned": observed,
                              "raw": raw_pin, "tensor": captured["metadata"]})
            if len(metadata) > 16384:
                raise ValueError("bounded capture metadata; raw already retained")
            meta_pin = self._put(stem + ".metadata.json", metadata)
            record = {"schema": "hepta.head-return-complete.v1", "index": index,
                      "run": self.run, "intent": intent, "returned": observed,
                      "raw": raw_pin, "metadata": meta_pin,
                      "semantic_validation": "not_yet_performed"}
            self._put(stem + ".complete.json", _json(record))
        except BaseException as error:
            self._failure(stem, "return_retention_failed", error)
            raise
        self.completed.append(record)
        return value

    def summary(self):
        return {"schema": "hepta.head-return-prefix-summary.v1",
                "directory_name": self.root.name, "run": dict(self.run),
                "operator_started": self.started, "operator_returned": self.returned,
                "complete_returns": len(self.completed),
                "complete_indices": [r["index"] for r in self.completed],
                "last_failure": None if self.last_failure is None else dict(self.last_failure),
                "complete_means": "retained, not semantically accepted",
                "capture_scope": "dense CPU logical contiguous element words, at most65536 bytes",
                "failure_scope": "prior complete returns survive; storage/capture failure may leave current return incomplete"}

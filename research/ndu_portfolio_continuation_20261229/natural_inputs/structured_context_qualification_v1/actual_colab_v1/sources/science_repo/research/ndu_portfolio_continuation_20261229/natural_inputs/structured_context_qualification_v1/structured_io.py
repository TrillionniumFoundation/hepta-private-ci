"""Bounded evidence and exact identities for the structured-context qualification."""
import hashlib
import json
import os
from pathlib import Path
import time
import traceback

import torch
from qualification_io import Evidence, identity, json_bytes
from qualified_context_io import all_parameters, tensor_digest
from structured_cases import RESOURCE

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def generation(model, head, kind, source_sha):
    rows = [dict(name=n, dtype=str(p.dtype), shape=list(p.shape), active=p.requires_grad,
                 sha256=tensor_digest(p)) for n, p in all_parameters(model, head)]
    declaration = dict(schema="hepta.structured-context-generation.v1", kind=kind,
        head_seed=head.seed, initialization=head.initialization, parameters=rows,
        model_configuration=model.configuration, source_freeze_sha256=source_sha,
        recurrence="original_embedding_at_slot_plus_persistent_residual_context")
    return hashlib.sha256(canonical(declaration)).hexdigest(), declaration

def read_json_exact(path, expected_sha, maximum=65536):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("bounded regular JSON identity input")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("JSON input identity")
    return json.loads(raw), dict(bytes=len(raw), sha256=expected_sha)

def source_snapshot(repo, freeze_path, freeze_sha):
    value, freeze_identity = read_json_exact(freeze_path, freeze_sha)
    if value["schema"] != "hepta.structured-context-source-freeze.v1":
        raise ValueError("structured source freeze schema")
    if not 15 <= len(value["files"]) <= 32:
        raise ValueError("bounded source inventory")
    result = {}
    for row in value["files"]:
        relative = row["relative_path"]
        part = Path(relative)
        if part.is_absolute() or ".." in part.parts or relative in result:
            raise ValueError("unique safe source relative path")
        path = Path(repo).resolve() / part
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
            raise ValueError("bounded source file")
        actual = identity(path)
        if actual != {key: row[key] for key in ("bytes", "sha256")}:
            raise ValueError("source bytes changed: " + relative)
        result[relative] = actual
    return dict(freeze=freeze_identity, files=result)

def private_copy(item, depth=0):
    if depth > 12:
        raise ValueError("bounded private tree")
    if isinstance(item, torch.Tensor):
        return item.detach().cpu().clone()
    if isinstance(item, dict):
        if any(type(key) is not str for key in item):
            raise ValueError("private dictionary keys must be strings")
        return {key: private_copy(value, depth+1) for key, value in item.items()}
    if isinstance(item, (list, tuple)):
        return [private_copy(value, depth+1) for value in item]
    if item is None or type(item) in (str, int, bool):
        return item
    raise ValueError("Tensor and explicitly typed basic private metadata only")

def estimated_size(item, depth=0):
    if depth > 12:
        raise ValueError("bounded private tree")
    if isinstance(item, torch.Tensor):
        return item.numel()*item.element_size()+4096
    if isinstance(item, dict):
        if any(type(key) is not str for key in item):
            raise ValueError("private string keys")
        return 4096+sum(len(k.encode())+estimated_size(v, depth+1) for k,v in item.items())
    if isinstance(item, (tuple, list)):
        return 4096+sum(estimated_size(v, depth+1) for v in item)
    if item is None or type(item) in (str,int,bool):
        return len(str(item).encode())+128
    raise ValueError("private metadata floats require an explicit finite JSON string")

class StructuredEvidence(Evidence):
    def __init__(self, output):
        super().__init__(output)
        self.episodes = []
        self.backward = []
        self.stream_counts = {"image": 0, "speech": 0}
        self.auxiliary = {k: dict(fd_endpoints=0, fd_pairs=0, prefix_records=0,
            poison_retries=0, reset_completed=0) for k in ("image", "speech")}
        self.active_stream = None
        self.private_live = {}

    def private_stage(self, name, value):
        if name in self.private_live or name in self.private_files:
            raise ValueError("unique private evidence stage")
        self.private_live[name] = value
        return value

    def flush_private(self, name):
        result = self.save_tensors(name, self.private_live[name])
        del self.private_live[name]
        return result

    def retain_pending(self):
        for name in list(self.private_live):
            try:
                if name not in self.private_files:
                    self.flush_private(name)
            except BaseException as error:
                self.retention_errors.append(dict(type=type(error).__name__,
                    error=str(error)[:512], pending_private_stage=name))

    def episode(self, kind, label, stream):
        row = dict(kind=kind, label=label, generation=stream.generation,
                   attempts=stream.events)
        self.episodes.append(row)
        self.stream_counts[kind] += 1
        self.live["last_episode"] = row
        return stream

    def emit(self, stage, detail=None):
        if self.meter is not None:
            self.meter.flush()
        super().emit(stage, detail)

    def backward_call(self, kind, label, loss, targets):
        row = dict(kind=kind, label=label, status="STARTED",
                   targets=len(targets), elapsed_seconds=None)
        self.backward.append(row)
        started = time.monotonic()
        self.check()
        try:
            result = torch.autograd.grad(loss, targets, allow_unused=False)
            row["status"] = "SUCCEEDED"
            return result
        except BaseException as error:
            row.update(status="FAILED", error_type=type(error).__name__,
                       error=str(error)[:512], unobserved_backward_work_unknown=True)
            raise
        finally:
            row["elapsed_seconds"] = time.monotonic()-started

    def save_tensors(self, name, value):
        if Path(name).name != name or not name.endswith(".pt"):
            raise ValueError("one private tensor basename")
        available = min(RESOURCE["private_file_max_bytes"],
            RESOURCE["private_total_max_bytes"]-sum(r["bytes"] for r in self.private_files.values()))
        if estimated_size(value)+65536 > available:
            raise ValueError("private capacity precheck")
        path = self.private/name
        class Writer:
            def __init__(self, raw):
                self.raw, self.written, self.bound_failed = raw, 0, False
            def write(self, data):
                size = memoryview(data).nbytes
                if self.written+size > available:
                    self.bound_failed = True
                    raise ValueError("actual private byte cap")
                count = self.raw.write(data)
                self.written += count
                if count != size:
                    raise OSError("short private write")
                return count
            def flush(self):
                self.raw.flush()
            def tell(self):
                return self.raw.tell()
        writer = None
        try:
            with path.open("xb") as raw:
                writer = Writer(raw)
                torch.save(private_copy(value), writer)
                raw.flush()
                os.fsync(raw.fileno())
        except BaseException as error:
            if path.exists():
                self.private_files[name] = identity(path)
            self.retention_errors.append(dict(type=type(error).__name__, error=str(error)[:512],
                partial_private_file=name, byte_limit_reached=bool(writer and writer.bound_failed)))
            raise
        self.private_files[name] = identity(path)
        if self.private_files[name]["bytes"] > available:
            raise AssertionError("private byte accounting")
        return self.private_files[name]

    def preserve_failure(self, error):
        self.retain_pending()
        try:
            if self.meter is not None:
                self.meter.flush()
            self.write_json("FAILURE.json", dict(schema="hepta.structured-context-failure.v1",
                status="FAILED", error_type=type(error).__name__, error=str(error)[:1024],
                traceback=traceback.format_exc()[-8192:], evidence=self.snapshot(),
                episodes=self.episodes, actual_backward=self.backward,
                auxiliary=self.auxiliary, training_updates=0, scalar_root_calls=0,
                hard_kill_restore_and_unobserved_work_not_claimed=True))
        except BaseException as retention_error:
            self.retention_errors.append(dict(type=type(retention_error).__name__,
                                             error=str(retention_error)[:512]))

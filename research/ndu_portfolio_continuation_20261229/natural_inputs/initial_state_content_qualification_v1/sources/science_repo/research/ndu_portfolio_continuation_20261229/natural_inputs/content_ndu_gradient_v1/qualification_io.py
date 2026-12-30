"""Bounded evidence and actual hooks for the content-gradient qualification."""
import hashlib
import json
import math
import os
from pathlib import Path
import time
import traceback


def identity(path):
    path = Path(path)
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def source_snapshot(repo, freeze_path, expected_sha256):
    root = Path(repo).resolve()
    freeze = Path(freeze_path)
    if freeze.is_symlink() or not freeze.is_file() or freeze.stat().st_size > 65536:
        raise ValueError("bounded source freeze")
    raw = freeze.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("source freeze identity")
    declaration = json.loads(raw)
    if declaration["schema"] != "hepta.content-gradient-source-freeze.v1":
        raise ValueError("source freeze schema")
    rows = declaration["files"]
    if not isinstance(rows, list) or not 10 <= len(rows) <= 24:
        raise ValueError("bounded exact source inventory")
    result = {}
    for row in rows:
        relative = row["relative_path"]
        if relative in result or Path(relative).is_absolute() or ".." in Path(relative).parts:
            raise ValueError("duplicate or unsafe source path")
        path = root / relative
        if (path.is_symlink() or not path.is_file() or
                path.stat().st_size != row["bytes"] or path.stat().st_size > 65536):
            raise ValueError("exact source file required")
        actual = identity(path)
        if actual != dict(bytes=row["bytes"], sha256=row["sha256"]):
            raise ValueError("scientific source identity: " + relative)
        result[relative] = actual
    return result


def tensor_summary(tensor):
    import torch
    value = tensor.detach()
    finite = bool(torch.isfinite(value).all())
    squared = float(value.double().square().sum()) if finite else None
    if squared is not None and not math.isfinite(squared):
        squared = None
    return dict(shape=list(value.shape), dtype=str(value.dtype),
                finite=finite, squared_l2=squared)


class Evidence:
    def __init__(self, output):
        self.output = Path(output).resolve()
        if self.output.exists():
            raise ValueError("new output directory required")
        self.output.mkdir(parents=True, mode=0o700)
        self.private = self.output / "private"
        self.private.mkdir(mode=0o700)
        self.started = time.monotonic()
        self.deadline = self.started + 180
        self.stage = "created"
        self.events = []
        self.private_files = {}
        self.retention_errors = []
        self.completed = []
        self.meter = None
        self.trace = None
        self.live = {}
        self.input_files = None

    def check(self):
        if time.monotonic() >= self.deadline:
            raise TimeoutError("frozen 180-second internal budget")
        if len(self.events) >= 256:
            raise RuntimeError("bounded phase evidence exhausted")

    def write_json(self, name, value):
        if Path(name).name != name:
            raise ValueError("one evidence basename required")
        raw = json_bytes(value)
        if len(raw) > 4 * 1024 * 1024:
            raise ValueError("bounded public JSON")
        with (self.output / name).open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return identity(self.output / name)

    def snapshot(self):
        return dict(stage=self.stage, elapsed_seconds=time.monotonic()-self.started,
                    completed_modalities=list(self.completed), live=self.live,
                    observed_meter=self.meter.snapshot() if self.meter is not None else None,
                    implicit_trace=list(self.trace.records) if self.trace is not None else [],
                    private_files=dict(self.private_files), retention_errors=list(self.retention_errors))

    def emit(self, stage, detail=None):
        self.stage = stage
        row = dict(index=len(self.events), stage=stage,
                   elapsed_seconds=time.monotonic()-self.started,
                   detail=detail, meter=self.meter.totals() if self.meter is not None else None)
        raw = (json.dumps(row, sort_keys=True, allow_nan=False) + "\n").encode()
        with (self.output / "PARTIAL.jsonl").open("ab") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        self.events.append(row)
        self.check()

    def save_tensors(self, name, value):
        import torch
        if Path(name).name != name or not name.endswith(".pt"):
            raise ValueError("one private tensor basename required")
        def copy(item, depth=0):
            if depth > 12:
                raise ValueError("bounded private tree")
            if isinstance(item, torch.Tensor):
                return item.detach().cpu().clone()
            if isinstance(item, dict):
                if any(type(key) is not str for key in item):
                    raise ValueError("string private tensor keys")
                return {key: copy(part, depth+1) for key, part in item.items()}
            if isinstance(item, (list, tuple)):
                return [copy(part, depth+1) for part in item]
            if item is None or type(item) in (str, int, bool):
                return item
            raise ValueError("private file accepts tensors and explicit basic metadata only")
        path = self.private / name
        with path.open("xb") as stream:
            torch.save(copy(value), stream)
            stream.flush()
            os.fsync(stream.fileno())
        self.private_files[name] = identity(path)
        return self.private_files[name]

    def preserve_failure(self, error):
        record = dict(schema="hepta.content-gradient-failure.v1", status="FAILED",
                      error_type=type(error).__name__, error=str(error)[:1024],
                      traceback=traceback.format_exc()[-8192:], evidence=self.snapshot(),
                      scientific_reexecution=False, training_updates=0,
                      hard_kill_physical_work_or_finally_restore_not_claimed=True)
        try:
            self.write_json("FAILURE.json", record)
        except BaseException as preservation_error:
            self.retention_errors.append(dict(type=type(preservation_error).__name__,
                                              error=str(preservation_error)[:512]))


class ForwardMeter:
    def __init__(self, evidence):
        self.evidence = evidence
        self.rows = []
        self.handles = []
        self.counts = dict(full_forward_entries=0, full_forward_completed=0,
                           stem_entries=0, decoder_entries=0, completed_block_events=0,
                           completed_dense_macs=0, completed_output_tensor_bytes=0)

    def add(self, kind, event, values):
        if len(self.rows) >= 1024:
            raise RuntimeError("bounded actual hook observations")
        self.rows.append(dict(index=len(self.rows), kind=kind, event=event,
                              stage=self.evidence.stage, **values))

    def attach(self, kind, model):
        import torch
        def enter(module, args):
            self.evidence.check()
            self.counts["full_forward_entries"] += 1
            self.add(kind, "model_enter", dict(shape=list(args[0].shape)))
        def done(module, args, output):
            self.counts["full_forward_completed"] += 1
            tensor = output["reconstruction"]
            size = tensor.numel() * tensor.element_size()
            self.counts["completed_output_tensor_bytes"] += size
            self.add(kind, "model_complete", dict(output_bytes=size))
        def root(name):
            def hook(module, args):
                self.counts[name + "_entries"] += 1
                self.add(kind, name + "_enter", dict(shape=list(args[0].shape)))
            return hook
        def block(module, args, output):
            events = args[0].shape[0] * args[0].shape[1]
            self.counts["completed_block_events"] += events
            self.add(kind, "block_complete", dict(events=events))
        def linear(name):
            def hook(module, args, output):
                value = args[0]
                macs = value.numel() * module.out_features
                self.counts["completed_dense_macs"] += macs
                self.add(kind, "linear_complete", dict(site=name, macs=macs))
            return hook
        self.handles += [model.register_forward_pre_hook(enter),
                         model.register_forward_hook(done),
                         model.stem.register_forward_pre_hook(root("stem")),
                         model.decoder.register_forward_pre_hook(root("decoder"))]
        self.handles += [site.register_forward_hook(block) for site in model.stem.blocks]
        self.handles += [site.register_forward_hook(linear(name))
                         for name, site in model.named_modules() if isinstance(site, torch.nn.Linear)]

    def totals(self):
        return dict(self.counts)

    def snapshot(self):
        return dict(counts=self.totals(), rows=list(self.rows),
                    failed_partial_counts_are_observed_entries_and_completed_hooks_only=True,
                    omitted_work=["nonlinearities", "backward", "scalar root iterations",
                                  "I/O", "unobserved work inside a failed kernel"])

    def detach(self):
        for handle in self.handles:
            handle.remove()
        self.handles = []

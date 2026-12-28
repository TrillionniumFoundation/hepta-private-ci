"""One head-only local-session transition; no distributed owner authority."""
import copy
from collections import Counter
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import threading
import zipfile

import numpy as np
import torch

from tools.hcsn.direct_stem_20261227 import head_patch, session_state_v1 as snapshots
from tools.hcsn.direct_stem_20261227.consumer import forward_checked, load_direct_stem
from tools.hcsn.direct_stem_20261227.session_replay_v1_2 import checked_source_pins
from tools.hcsn.direct_stem_20261227.upstream.model import HCSNBlock, HCSNStem
from tools.hcsn.direct_stem_20261227.upstream.config import parameter_manifest

HERE = Path(__file__).resolve().parent
SCHEMA = "hepta.hcsn.edited-session.transition.v1"
WORK = Counter()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_bytes(path, limit=2 * 1024 * 1024):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size <= limit, "bounded regular artifact required")
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
        require(len(raw) == before.st_size and before.st_mtime_ns == after.st_mtime_ns,
                "artifact changed during read")
        return raw


def read_json(path):
    return json.loads(read_bytes(path, 65536), object_pairs_hook=snapshots._unique,
                      parse_constant=lambda value: require(False, "nonfinite JSON"))


def publish(path, raw):
    """New immutable artifact only; existing files are never overwritten."""
    fd, temporary = tempfile.mkstemp(prefix=".edit-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path, follow_symlinks=False)
    finally:
        os.unlink(temporary)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def sources():
    WORK["source_identity_calls"] += 1
    result = {"direct/" + name: value for name, value in checked_source_pins().items()}
    for path in (Path(snapshots.__file__), HERE / "session.py", HERE / "PROTOCOL.json"):
        result[path.name] = sha(path.read_bytes())
    return result


def fingerprint(model, ledger):
    require(type(model) is HCSNStem and not list(model.buffers()), "exact unbuffered HCSNStem required")
    allowed = (HCSNStem, HCSNBlock, torch.nn.ModuleList, torch.nn.ModuleDict, torch.nn.Linear)
    for module in model.modules():
        require(type(module) in allowed and not module.training and "forward" not in module.__dict__
                and not module._forward_hooks and not module._forward_pre_hooks
                and not module._backward_hooks, "unsupported mutable execution behavior")
    configuration = asdict(model.config)
    for block in model.blocks:
        require(asdict(block.config) == configuration
                and block.residual_scale == model.config.effective_residual_scale,
                "body configuration changed")
    expected = {row["name"]: list(row["shape"]) for row in parameter_manifest(model.config)}
    parameters = dict(model.named_parameters())
    require(parameters.keys() == expected.keys(), "parameter inventory changed")
    body = hashlib.sha256(encoded(configuration))
    heads = {}
    ledger["model_fingerprint_passes"] += 1
    WORK["model_fingerprint_passes"] += 1
    for name, parameter in sorted(parameters.items()):
        require(parameter.device.type == "cpu" and parameter.dtype == torch.float32
                and not parameter.requires_grad and parameter.grad is None
                and list(parameter.shape) == expected[name], "parameter execution contract")
        raw = parameter.detach().numpy().tobytes(order="C")
        ledger["model_fingerprint_bytes"] += len(raw)
        WORK["model_fingerprint_bytes"] += len(raw)
        if name.startswith("heads."):
            heads[name] = sha(raw)
        else:
            body.update(encoded([name, expected[name]]))
            body.update(raw)
    return {"body": body.hexdigest(), "heads": heads}


@dataclass(frozen=True)
class Prepared:
    directory: Path
    token: str
    record_sha256: str
    marker_sha256: str
    model: object


class LocalSession:
    """Caller owns this object; direct mutation of private state is unsupported.

    Normal inference and adoption share one lock. Detached candidate views
    share the body but copy the small heads. The full body is rehashed.
    """
    def __init__(self, checkpoint, *, session_id, encoder_id, preprocess_id,
                 projection_id, generation=7, batch=1):
        self._lock = threading.RLock()
        self._ledger = dict(checkpoint_loads=1, forward_events=0, model_fingerprint_passes=0,
                            model_fingerprint_bytes=0, source_checks=1,
                            head_clone_scalars=0, patch_validations=0, snapshot_writes=0)
        self._sources = sources()
        WORK["checkpoint_load_attempts"] += 1
        self._model, self.load_receipt = load_direct_stem(checkpoint)
        self._identity = fingerprint(self._model, self._ledger)
        shape = [self._model.config.layers, batch, self._model.config.width]
        self._binding = dict(base_manifest_sha256=self.load_receipt["manifest_sha256"],
            consumer_source_sha256=self.load_receipt["consumer_source_sha256"], head_edit=None,
            session_id=session_id, encoder_id=encoder_id, preprocess_id=preprocess_id,
            projection_id=projection_id, generation=generation, state_shape=shape,
            numerical_profile=snapshots.numerical_profile(self._model, "sequential"))
        snapshots.validate_binding(self._binding)
        self._b = np.full(shape, self._model.config.initial_boundary, dtype="<f4")
        self._a = np.full(shape, self._model.config.initial_ready, dtype="<f4")
        self._cursor = 0

    def inspect(self):
        with self._lock:
            return dict(binding=copy.deepcopy(self._binding), cursor=self._cursor,
                        b=self._b.copy(), ready=self._a.copy(), identity=copy.deepcopy(self._identity),
                        ledger=dict(self._ledger))

    def _check(self):
        self._ledger["source_checks"] += 1
        require(sources() == self._sources, "source changed")
        require(snapshots.numerical_profile(self._model, "sequential") == self._binding["numerical_profile"],
                "execution profile changed")
        require(fingerprint(self._model, self._ledger) == self._identity, "actual model bytes changed")

    def _token(self):
        return sha(encoded([self._binding, self._cursor, self._identity,
                            sha(self._b.tobytes()), sha(self._a.tobytes())]))

    def advance(self, values):
        """Return copied outputs; update live state only after a full success."""
        with self._lock:
            self._check()
            require(isinstance(values, np.ndarray) and values.dtype == np.float32
                    and values.ndim == 3 and values.shape[0] == self._binding["state_shape"][1]
                    and values.shape[1] > 0 and values.shape[2] == 32, "event input contract")
            require(self._cursor + values.shape[1] < 2**63, "cursor exhausted")
            state = [(torch.from_numpy(b.copy()), torch.from_numpy(a.copy()))
                     for b, a in zip(self._b, self._a)]
            collected = {}
            for index in range(values.shape[1]):
                self._ledger["forward_events"] += 1
                WORK["forward_event_attempts"] += 1
                result = forward_checked(self._model, torch.from_numpy(values[:, index:index+1].copy()),
                                         state=state, scan_mode="sequential")
                state = result["state"]
                output = dict(hidden=result["hidden"], **{"head."+k: v for k, v in result["heads"].items()})
                for key, tensor in output.items():
                    value = tensor.detach().numpy().copy()
                    require(np.isfinite(value).all(), "nonfinite output")
                    collected.setdefault(key, []).append(value)
            b, a = (np.stack([pair[j].detach().numpy() for pair in state]) for j in (0, 1))
            b, a = (snapshots._state(v, self._binding["state_shape"]) for v in (b, a))
            self._check()
            self._b, self._a = b, a
            self._cursor += values.shape[1]
            return {k: np.concatenate(v, axis=1) for k, v in collected.items()} | {"b": b.copy(), "ready": a.copy()}

    def _patch_view(self, directory):
        metadata = read_json(directory / "head_edit.json")
        with zipfile.ZipFile(directory / "head_edit.npz") as archive:
            require(sorted(archive.namelist()) == ["bias.npy", "old_bias.npy", "old_weight.npy", "weight.npy"]
                    and all(i.compress_type == zipfile.ZIP_STORED and i.file_size <= 2*1024*1024
                            for i in archive.infolist()), "patch member encoding")
        candidate = copy.copy(self._model)
        candidate._modules = self._model._modules.copy()
        candidate.heads = copy.deepcopy(self._model.heads)
        self._ledger["head_clone_scalars"] += sum(p.numel() for p in candidate.heads.parameters())
        WORK["head_clone_scalars"] += sum(p.numel() for p in candidate.heads.parameters())
        self._ledger["patch_validations"] += 1
        WORK["patch_validation_attempts"] += 1
        head_patch.install_cpu(candidate, directory, self._binding["base_manifest_sha256"], checked_source_pins())
        head = metadata["head"]
        with np.load(directory / "head_edit.npz", allow_pickle=False) as arrays:
            for key in ("weight", "bias"):
                require(arrays["old_"+key].tobytes() == getattr(self._model.heads[head], key).detach().numpy().tobytes(),
                        "patch prior head differs in raw bytes")
        identity = fingerprint(candidate, self._ledger)
        require(identity["body"] == self._identity["body"], "candidate body differs")
        require(all(value == identity["heads"][key] for key, value in self._identity["heads"].items()
                    if not key.startswith("heads."+head+".")), "candidate changed another head")
        return candidate, identity, head

    def prepare(self, patch_directory, directory, *, expected_binding):
        """Validate and persist a separate candidate; never mutate live heads."""
        with self._lock:
            snapshots.validate_binding(expected_binding)
            self._check()
            require(expected_binding == self._binding, "stale or mismatched expected binding")
            require(self._binding["head_edit"] is None, "one base-to-head transition only")
            token = self._token()
            directory = Path(directory)
            directory.mkdir(exist_ok=False)
            for name in ("head_edit.json", "head_edit.npz"):
                publish(directory / name, read_bytes(Path(patch_directory) / name))
            candidate, identity, head = self._patch_view(directory)
            binding = copy.deepcopy(self._binding)
            binding["generation"] += 1
            binding["head_edit"] = {"manifest_sha256": sha(read_bytes(directory / "head_edit.json")),
                                    "arrays_sha256": sha(read_bytes(directory / "head_edit.npz"))}
            WORK["snapshot_write_attempts"] += 1
            receipt = snapshots.save_snapshot(directory / "state.npz", self._b, self._a,
                next_event_index=self._cursor, binding=binding)
            self._ledger["snapshot_writes"] += 1
            record = dict(schema=SCHEMA, before_binding=self._binding, after_binding=binding,
                before_identity=self._identity, after_identity=identity, next_event_index=self._cursor,
                state_sha256=receipt["snapshot_sha256"], source=self._sources, prior_token=token, head=head)
            raw = encoded(record)
            publish(directory / "transition.json", raw)
            marker = encoded(dict(schema=SCHEMA, transition_sha256=sha(raw)))
            publish(directory / "READY.json", marker)
            return Prepared(directory, token, sha(raw), sha(marker), candidate)

    def adopt(self, prepared):
        """One in-process CAS; the ADOPTED marker is the recovery boundary."""
        with self._lock:
            self._check()
            require(prepared.token == self._token(), "stale prepared session")
            directory = prepared.directory
            require(sha(read_bytes(directory / "transition.json")) == prepared.record_sha256
                    and sha(read_bytes(directory / "READY.json")) == prepared.marker_sha256,
                    "prepared metadata changed")
            record = read_json(directory / "transition.json")
            require(read_json(directory / "READY.json") == dict(schema=SCHEMA, transition_sha256=prepared.record_sha256),
                    "prepared marker points elsewhere")
            require(record["prior_token"] == prepared.token and record["before_binding"] == self._binding
                    and record["before_identity"] == self._identity and record["source"] == self._sources,
                    "prepared lineage changed")
            require(record["next_event_index"] == self._cursor, "prepared cursor changed")
            binding = record["after_binding"]
            expected = copy.deepcopy(self._binding)
            expected["generation"] += 1
            expected["head_edit"] = {"manifest_sha256": sha(read_bytes(directory / "head_edit.json")),
                                     "arrays_sha256": sha(read_bytes(directory / "head_edit.npz"))}
            require(binding == expected, "prepared patch or binding changed")
            require(fingerprint(prepared.model, self._ledger) == record["after_identity"], "candidate model changed")
            candidate, identity, head = self._patch_view(directory)
            require(identity == record["after_identity"] and head == record["head"], "published candidate differs")
            require(expected["head_edit"] == {"manifest_sha256": sha(read_bytes(directory / "head_edit.json")),
                                               "arrays_sha256": sha(read_bytes(directory / "head_edit.npz"))},
                    "patch changed during validation")
            b, a, snapshot = snapshots.load_snapshot(directory / "state.npz", expected_binding=binding,
                                                     expected_next_event_index=self._cursor)
            require(snapshot["snapshot_sha256"] == record["state_sha256"]
                    and b.tobytes() == self._b.tobytes() and a.tobytes() == self._a.tobytes(),
                    "prepared state changed")
            # A failed exclusive link leaves the live session unchanged.
            os.link(directory / "READY.json", directory / "ADOPTED.json", follow_symlinks=False)
            self._model, self._binding, self._identity = candidate, binding, identity
            durable = True
            try:
                fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
            except OSError:
                durable = False  # Adoption happened; never call this a rejection.
            return dict(adopted=True, marker_sha256=prepared.marker_sha256,
                        generation=binding["generation"], cursor=self._cursor, directory_synced=durable)

    @classmethod
    def resume(cls, checkpoint, directory, *, expected_marker_sha256, expected_binding,
               expected_next_event_index):
        """Trusted expected identities are mandatory; hashes are not authority."""
        directory = Path(directory)
        marker_raw = read_bytes(directory / "ADOPTED.json")
        require(sha(marker_raw) == expected_marker_sha256, "adoption marker identity")
        marker = read_json(directory / "ADOPTED.json")
        raw = read_bytes(directory / "transition.json")
        require(set(marker) == {"schema", "transition_sha256"} and marker["schema"] == SCHEMA
                and sha(raw) == marker["transition_sha256"], "transition identity")
        record = read_json(directory / "transition.json")
        snapshots.validate_binding(expected_binding)
        require(record["schema"] == SCHEMA and record["after_binding"] == expected_binding
                and record["next_event_index"] == expected_next_event_index
                and record["source"] == sources(), "resume identity contract")
        previous = record["before_binding"]
        session = cls(checkpoint, **{key: previous[key] for key in
            ("session_id", "encoder_id", "preprocess_id", "projection_id", "generation")},
            batch=previous["state_shape"][1])
        require(session._binding == previous and session._identity == record["before_identity"],
                "resume baseline differs")
        expected = copy.deepcopy(previous)
        expected["generation"] += 1
        expected["head_edit"] = {"manifest_sha256": sha(read_bytes(directory / "head_edit.json")),
                                 "arrays_sha256": sha(read_bytes(directory / "head_edit.npz"))}
        require(expected == expected_binding, "resume migration or patch identity")
        candidate, identity, head = session._patch_view(directory)
        require(identity == record["after_identity"] and head == record["head"], "resume actual model differs")
        b, a, snapshot = snapshots.load_snapshot(directory / "state.npz", expected_binding=expected_binding,
                                                 expected_next_event_index=expected_next_event_index)
        require(snapshot["snapshot_sha256"] == record["state_sha256"], "resume snapshot identity")
        session._model = candidate
        session._binding, session._identity = copy.deepcopy(expected_binding), identity
        session._b, session._a, session._cursor = b, a, expected_next_event_index
        session._check()
        return session

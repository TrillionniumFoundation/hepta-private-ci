"""Isolated P641 functional transaction using one original owned HIA lease.

Within the same stable journal/profile/owner, an unfinished intent is UNKNOWN
and never replays through a new instance or request key. This is not a global
deduplication claim across separately authorized journals or owners.
Historical receipts make no current deployment claim. This is not native
Actor/quality evaluation.
"""
import fcntl
import os
from pathlib import Path
import stat
import threading
import uuid
from . import p641_words as p641
from .artifacts import atomic_create
from .errors import canonical, digest, loads
from .native_quality import read_bound

PROFILE = "hepta.weight.p641-owned-functional-transaction.v1"
FIELDS = {"schema", "owner", "source_files", "before_checkpoint", "before_network", "stage_network",
          "radius", "kernel_source", "native_artifact", "native_image", "native_metadata_sha256",
          "target_slot", "generation", "service_identity", "max_native_calls"}


def demand(condition, message):
    if not condition:
        raise ValueError(message)


class P641Transaction:
    def __init__(self, service, policy, directory, profile, *, create):
        self.service, self.policy = service, policy
        self.profile = loads(canonical(profile))
        demand(set(self.profile) == FIELDS and profile["schema"] == PROFILE, "unsupported typed F64 profile")
        demand(type(profile["max_native_calls"]) is int and profile["max_native_calls"] == 2
               and profile["generation"] == "1", "fixed two-call generation-one profile")
        demand(type(profile["owner"]) is str and profile["owner"].startswith("p641/"), "isolated P641 owner required")
        demand(type(profile["target_slot"]) is str and profile["target_slot"].startswith("p641/"), "isolated P641 slot required")
        self.directory = Path(directory)
        demand(self.directory.is_absolute() and not self.directory.is_symlink(), "private absolute journal required")
        if create:
            self.directory.mkdir(mode=0o700, parents=False, exist_ok=False)
        info = self.directory.stat()
        demand(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid() and not info.st_mode & 0o077,
               "private owner journal has wrong permissions")
        self.lock_fd = os.open(self.directory / "LOCK", os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_CREAT, 0o600)
        self.thread_lock = threading.RLock()
        self.pid, self.boot = os.getpid(), uuid.uuid4().hex
        self.profile_sha256 = digest(self.profile)
        self.creator = bool(create)
        self.owner = None
        try:
            info = os.fstat(self.lock_fd)
            demand(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                   and info.st_nlink == 1 and not info.st_mode & 0o077,
                   "private ordinary lock required")
            if create:
                self._write("PROFILE.json", self.profile)
                self._write("BOOT.json", {"pid": self.pid, "boot": self.boot})
            else:
                demand(self._read("PROFILE.json") == self.profile, "cold profile differs from original")
        except BaseException:
            self.detach()
            raise

    def _write(self, name, payload):
        atomic_create(self.directory / name, canonical({"payload": payload, "sha256": digest(payload)}))

    def _read(self, name):
        path = self.directory / name
        fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            before = os.fstat(stream.fileno())
            demand(stat.S_ISREG(before.st_mode) and before.st_uid == os.geteuid()
                   and before.st_nlink == 1 and not before.st_mode & 0o077
                   and before.st_size < 4 * 1024 * 1024, "invalid immutable journal record")
            raw = stream.read(4 * 1024 * 1024)
            after = os.fstat(stream.fileno())
        identity = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        demand(len(raw) == before.st_size and identity(before) == identity(after), "journal changed while reading")
        value = loads(raw)
        demand(set(value) == {"payload", "sha256"} and digest(value["payload"]) == value["sha256"], "journal identity differs")
        return value["payload"]

    def _guard(self):
        p = self.profile
        demand(self._read("PROFILE.json") == p, "original typed profile changed")
        demand(self.service.identities == p["service_identity"], "native service implementation changed")
        for desc in p["source_files"].values():
            read_bound(self.policy, desc)
        read_bound(self.policy, p["kernel_source"])
        before = read_bound(self.policy, p["before_checkpoint"])
        old = read_bound(self.policy, p["before_network"])
        stage = read_bound(self.policy, p["stage_network"])
        demand(p641.pin(before) == p641.BASE_CHECKPOINT and p641.network_bytes(p641.decode(before)) == old,
               "complete original E6 checkpoint/network binding changed")
        p641.records(old, stage)
        p641.materialize(before, stage, p["radius"])
        image, metadata = self.service.store.get(p["native_artifact"], kind="native")
        demand(p641.pin(image) == p["native_image"] and digest(metadata) == p["native_metadata_sha256"],
               "complete native image or metadata changed")
        expected = {"abi": "hepta.hia.agent.borrowed-byte-snapshots.v1", "params": ["readbuf", "mutbuf"],
                    "returns": ["u32"], "max_buffer_bytes": p641.ABI_LIMIT}
        demand(metadata["signatures"][p641.FUNCTION] == expected, "typed borrowed snapshot ABI differs")
        demand(metadata["foreign_buffer_exports"] == [[p641.FUNCTION, p641.ABI_LIMIT]], "foreign buffer domain differs")
        return before, old, stage

    def _call(self, label, patch, payload, lease):
        self._guard()
        request = {"acquire_request_id": "acquire/p641", "request_id": "native/" + label,
                   "function": p641.FUNCTION, "arguments": [{"bytes_hex": patch.hex()}, {"bytes_hex": payload.hex()}]}
        self._write(label + ".intent.json", request)
        result = self.owner.invoke(**request)
        self._write(label + ".terminal.json", result)
        p = self.profile
        demand(result.get("termination_confirmed") is True and result.get("status") == "returned"
               and result.get("values") == [0] and result.get("generation") == p["generation"]
               and result.get("artifact") == p["native_artifact"], "native call lacks matching successful terminal")
        demand(type(result.get("buffers")) is list and len(result["buffers"]) == 2, "incomplete native buffers")
        buffers = []
        for i, desc in enumerate(result["buffers"]):
            raw, meta = self.service.store.get(desc["artifact"], kind="invocation-buffer")
            demand(desc["argument"] == i and desc["kind"] == ("readbuf" if i == 0 else "mutbuf")
                   and desc["byte_length"] == len(raw) and desc["sha256"] == p641.pin(raw)["sha256"], "buffer descriptor mismatch")
            expected = {"argument": i, "artifact": p["native_artifact"], "function": p641.FUNCTION,
                        "generation": p["generation"], "lease": lease["id"], "termination_confirmed": True}
            demand(meta == expected, "native buffer owner/generation metadata mismatch")
            buffers.append(raw)
        demand(buffers[0] == patch and len(buffers[1]) == p641.BUFFER_BYTES, "readbuf changed or F64 extent differs")
        self._guard()
        return buffers[1], result

    def execute(self, request_id, *, expected_profile_sha256):
        with self.thread_lock:
            fcntl.flock(self.lock_fd, fcntl.LOCK_EX)
            try:
                return self._execute_locked(request_id, expected_profile_sha256)
            finally:
                fcntl.flock(self.lock_fd, fcntl.LOCK_UN)

    def _execute_locked(self, request_id, expected):
        demand(type(request_id) is str and request_id and len(request_id) <= 128, "bounded request key required")
        demand(expected == self.profile_sha256, "profile key differs")
        request = {"request_id": request_id, "profile_sha256": expected}
        try:
            before, old, stage = self._guard()
        except Exception as error:
            return {"status": "NOT_EVALUATED", "reason": "PROFILE_OR_INPUT_CHANGED", "error": str(error), "new_native_calls": 0}
        if (self.directory / "INTENT.json").exists():
            original = self._read("INTENT.json")
            if original["request"] != request:
                return {"status": "NOT_EVALUATED", "reason": "ORIGINAL_SESSION_ALREADY_USED", "new_native_calls": 0}
            if (self.directory / "DONE.json").exists():
                return {"status": "HISTORICAL_RECEIPT", "receipt": self._read("DONE.json"),
                        "current_model_state_asserted": False, "new_native_calls": 0}
            return {"status": "UNKNOWN", "reason": "ORIGINAL_INTENT_UNFINISHED", "new_native_calls": 0}
        if not self.creator or self.pid != os.getpid() or self._read("BOOT.json") != {"pid": self.pid, "boot": self.boot}:
            return {"status": "NOT_EVALUATED", "reason": "COLD_BOOT_INSPECT_ONLY", "new_native_calls": 0}
        forward = p641.patch(old, stage)
        self._write("INTENT.json", {"request": request, "before": p641.pin(before), "before_network": p641.pin(old),
                                    "stage_network": p641.pin(stage), "forward_patch": p641.pin(forward)})
        try:
            p = self.profile
            self.owner = self.service.owned_slot_leases(p["owner"], {"profile_sha256": expected, "profile": p})
            acquire = {"target_slot": p["target_slot"], "expected_generation": p["generation"],
                       "expected_artifact": p["native_artifact"]}
            self._write("ACQUIRE.intent.json", {"request_id": "acquire/p641", **acquire})
            lease = self.owner.acquire("acquire/p641", **acquire)
            self._write("ACQUIRE.done.json", lease)
            actual_stage, forward_receipt = self._call("forward", forward, old, lease)
            demand(actual_stage == stage, "actual stage differs from the only fixed candidate")
            staged_checkpoint, bridge = p641.materialize(before, actual_stage, p["radius"])
            atomic_create(self.directory / "ACTUAL_STAGE.f64le", actual_stage)
            atomic_create(self.directory / "ACTUAL_STAGE.private.json.gz", staged_checkpoint)
            self._write("MATERIALIZATION.json", bridge)
            inverse = p641.patch(actual_stage, old)
            actual_inverse, inverse_receipt = self._call("inverse", inverse, actual_stage, lease)
            demand(actual_inverse == old, "complete 34592-byte native inverse differs")
            restored = p641.restore(staged_checkpoint, before, bridge, actual_inverse)
            atomic_create(self.directory / "ACTUAL_INVERSE.f64le", actual_inverse)
            atomic_create(self.directory / "RESTORED.private.json.gz", restored)
            demand(restored == before, "original full gzip was not restored byte for byte")
            self._guard()
            self._write("CLOSE.intent.json", {"expected_acquisitions": {"acquire/p641": acquire}})
            closed = self.owner.close(expected_acquisitions={"acquire/p641": acquire})
            self._write("CLOSE.done.json", closed)
            demand(closed["closed"] is True and closed["active"] == [] and closed["blocked"] == [], "original owner did not close")
            receipt = {"status": "FUNCTIONALLY_RESTORED", "request": request, "profile_sha256": expected,
                       "before": p641.pin(before), "staged": p641.pin(staged_checkpoint), "restored": p641.pin(restored),
                       "before_network": p641.pin(old), "actual_stage": p641.pin(actual_stage), "actual_inverse": p641.pin(actual_inverse),
                       "bridge": bridge, "forward_receipt": forward_receipt, "inverse_receipt": inverse_receipt,
                       "native_calls": 2, "lease_generation": lease["generation"], "lease": lease,
                       "closure": closed, "actual_stage_used_as_inverse_input": True,
                       "quality_evaluated": False, "production_adopt": False}
            self._write("DONE.json", receipt)
            return receipt
        except BaseException as error:
            return {"status": "UNKNOWN", "reason": "ORIGINAL_ATTEMPT_UNFINISHED", "error": str(error),
                    "original_owner": self.profile["owner"], "original_request": request, "replay_permitted": False}

    def detach(self):
        if self.lock_fd is not None:
            os.close(self.lock_fd)
            self.lock_fd = None

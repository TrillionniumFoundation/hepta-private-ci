"""Registered E6 word transaction in a quarantined original-owner session.

This subclass reuses the original journal, locks, native-buffer authentication,
execution wrapper and detach methods. Only registration/preflight and the
registered codec bridge differ. Source validation before importing these modules
is the responsibility of the trusted launcher. This is not a model-quality gate,
live model-revision CAS, adoption path, or proof of native neural arithmetic.
"""
from fractions import Fraction
import os
from pathlib import Path
import re
import stat
import sys
import threading
import uuid

import registered_e6 as codec
from . import artifacts, errors, native_p641_transaction as original
from . import native_quality, p641_words as p641


PROFILE = "hepta.weight.registered-e6-p641-quarantine-transaction.v1"
FIELDS = (original.FIELDS - {"radius"}) | {"registration"}
REGISTRATION_FIELDS = {"layout", "model_revision", "checkpoint_sha256",
                       "maximum_radius", "profile_id"}
SOURCE_NAMES = frozenset({"registered_e6", "registered_p641_transaction",
                          "native_p641_transaction", "native_quality",
                          "p641_words", "artifacts", "errors"})
demand = original.demand


def _registration(value):
    demand(type(value) is dict and set(value) == REGISTRATION_FIELDS,
           "closed registered checkpoint descriptor required")
    demand(value["layout"] == codec.LAYOUT, "registered layout differs")
    for key in ("checkpoint_sha256", "profile_id"):
        demand(type(value[key]) is str and re.fullmatch(r"[0-9a-f]{64}", value[key]),
               "registered lowercase SHA256 required: " + key)
    radius = value["maximum_radius"]
    demand(type(radius) is str and len(radius) <= 2500
           and re.fullmatch(r"[1-9][0-9]*(?:/[1-9][0-9]*)?", radius),
           "bounded positive exact radius string required")
    exact = Fraction(radius)
    demand(str(exact) == radius and exact.numerator.bit_length() <= 4096
           and exact.denominator.bit_length() <= 4096,
           "canonical bounded exact radius required")
    demand(type(value["model_revision"]) is str
           and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/+-]{0,127}", value["model_revision"]),
           "bounded explicit model revision required")
    return exact


def _loaded_modules():
    return {"registered_e6": codec,
            "registered_p641_transaction": sys.modules.get(__name__),
            "native_p641_transaction": original, "native_quality": native_quality,
            "p641_words": p641, "artifacts": artifacts, "errors": errors}


class RegisteredP641Transaction(original.P641Transaction):
    def __init__(self, service, policy, directory, profile, *, create):
        self.service, self.policy = service, policy
        self.profile = errors.loads(errors.canonical(profile))
        p = self.profile
        demand(type(p) is dict and set(p) == FIELDS and p["schema"] == PROFILE,
               "unsupported registered F64 transaction profile")
        demand(type(p["max_native_calls"]) is int and p["max_native_calls"] == 2,
               "fixed two-call registered transaction required")
        generation = p["generation"]
        demand(type(generation) is str and re.fullmatch(r"[1-9][0-9]{0,19}", generation)
               and int(generation) <= 2**64 - 1,
               "kernel generation must be a positive canonical uint64 string")
        for key in ("owner", "target_slot"):
            demand(type(p[key]) is str
                   and re.fullmatch(r"p641/registered/[A-Za-z0-9][A-Za-z0-9._/-]{0,95}", p[key]),
                   "isolated registered P641 namespace required: " + key)
        _registration(p["registration"])
        demand(type(p["source_files"]) is dict and set(p["source_files"]) == SOURCE_NAMES,
               "exactly seven loaded source bindings required")
        self.directory = Path(directory)
        demand(self.directory.is_absolute() and not self.directory.is_symlink(),
               "private absolute journal required")
        if create:
            self.directory.mkdir(mode=0o700, parents=False, exist_ok=False)
        info = self.directory.stat()
        demand(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
               and not info.st_mode & 0o077, "private owner journal has wrong permissions")
        self.lock_fd = os.open(self.directory / "LOCK",
                              os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_CREAT, 0o600)
        self.thread_lock = threading.RLock()
        self.pid, self.boot = os.getpid(), uuid.uuid4().hex
        self.profile_sha256 = errors.digest(self.profile)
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
                demand(self._read("PROFILE.json") == self.profile,
                       "cold profile differs from original")
        except BaseException:
            self.detach()
            raise

    def _guard(self):
        p = self.profile
        demand(self._read("PROFILE.json") == p, "original registered profile changed")
        demand(self.service.identities == p["service_identity"],
               "native service implementation changed")
        modules = _loaded_modules()
        demand(set(p["source_files"]) == SOURCE_NAMES, "loaded source set changed")
        paths = set()
        for name, module in modules.items():
            filename = getattr(module, "__file__", None)
            demand(type(filename) is str and Path(filename).is_absolute()
                   and str(Path(filename)) == filename and filename.endswith(".py")
                   and sys.modules.get(getattr(module, "__name__", None)) is module,
                   "ordinary loaded Python source required: " + name)
            desc = p["source_files"][name]
            demand(type(desc) is dict and desc.get("path") == filename,
                   "source descriptor does not bind actual loaded __file__: " + name)
            demand(filename not in paths, "loaded source paths must be distinct")
            paths.add(filename)
            native_quality.read_bound(self.policy, desc)
        native_quality.read_bound(self.policy, p["kernel_source"])
        before = native_quality.read_bound(self.policy, p["before_checkpoint"])
        old = native_quality.read_bound(self.policy, p["before_network"])
        stage = native_quality.read_bound(self.policy, p["stage_network"])
        registration = p["registration"]
        radius = _registration(registration)
        snapshot = codec.register_snapshot(
            before, model_revision=registration["model_revision"],
            expected_checkpoint_sha256=registration["checkpoint_sha256"],
            maximum_radius=radius)
        demand(snapshot.profile_id == registration["profile_id"]
               and old == snapshot.network, "registered checkpoint/profile/network binding changed")
        demand(codec.WORD_COUNT == p641.WORD_COUNT and codec.BUFFER_BYTES == p641.BUFFER_BYTES
               and tuple(codec.ALLOWED) == tuple(p641.ALLOWED), "registered P641 word layout differs")
        codec.make_p641_patch(snapshot, stage,
                              expected_model_revision=registration["model_revision"],
                              expected_profile_id=registration["profile_id"])
        image, metadata = self.service.store.get(p["native_artifact"], kind="native")
        demand(p641.pin(image) == p["native_image"]
               and errors.digest(metadata) == p["native_metadata_sha256"],
               "complete native image or metadata changed")
        expected = {"abi": "hepta.hia.agent.borrowed-byte-snapshots.v1",
                    "params": ["readbuf", "mutbuf"], "returns": ["u32"],
                    "max_buffer_bytes": p641.ABI_LIMIT}
        demand(metadata["signatures"][p641.FUNCTION] == expected,
               "typed borrowed snapshot ABI differs")
        demand(metadata["foreign_buffer_exports"] == [[p641.FUNCTION, p641.ABI_LIMIT]],
               "foreign buffer domain differs")
        return snapshot, old, stage

    def _execute_locked(self, request_id, expected):
        demand(type(request_id) is str and request_id and len(request_id) <= 128,
               "bounded request key required")
        demand(expected == self.profile_sha256, "profile key differs")
        request = {"request_id": request_id, "profile_sha256": expected}
        try:
            snapshot, old, stage = self._guard()
        except Exception as error:
            return {"status": "NOT_EVALUATED", "reason": "PROFILE_OR_INPUT_CHANGED",
                    "error": str(error), "new_native_calls": 0}
        if (self.directory / "INTENT.json").exists():
            original_intent = self._read("INTENT.json")
            if original_intent["request"] != request:
                return {"status": "NOT_EVALUATED", "reason": "ORIGINAL_SESSION_ALREADY_USED",
                        "new_native_calls": 0}
            if (self.directory / "DONE.json").exists():
                return {"status": "HISTORICAL_RECEIPT", "receipt": self._read("DONE.json"),
                        "current_model_state_asserted": False, "new_native_calls": 0}
            return {"status": "UNKNOWN", "reason": "ORIGINAL_INTENT_UNFINISHED", "new_native_calls": 0}
        if not self.creator or self.pid != os.getpid() or self._read("BOOT.json") != {"pid": self.pid, "boot": self.boot}:
            return {"status": "NOT_EVALUATED", "reason": "COLD_BOOT_INSPECT_ONLY", "new_native_calls": 0}
        expected_binding = {"expected_model_revision": snapshot.model_revision,
                            "expected_profile_id": snapshot.profile_id}
        forward = codec.make_p641_patch(snapshot, stage, **expected_binding)
        self._write("INTENT.json", {"request": request, "before": p641.pin(snapshot.checkpoint),
                                    "before_network": p641.pin(old), "stage_network": p641.pin(stage),
                                    "forward_patch": p641.pin(forward), "registered_profile_id": snapshot.profile_id})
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
            staged_checkpoint, bridge = codec.materialize_candidate(snapshot, actual_stage, **expected_binding)
            artifacts.atomic_create(self.directory / "ACTUAL_STAGE.f64le", actual_stage)
            artifacts.atomic_create(self.directory / "ACTUAL_STAGE.private.json.gz", staged_checkpoint)
            self._write("MATERIALIZATION.json", bridge)
            inverse = p641.patch(actual_stage, snapshot.network)
            actual_inverse, inverse_receipt = self._call("inverse", inverse, actual_stage, lease)
            demand(actual_inverse == snapshot.network, "complete 34592-byte native inverse differs")
            restored = codec.restore_candidate_bytes(
                snapshot, staged_checkpoint, bridge, actual_inverse, **expected_binding,
                expected_current_checkpoint_sha256=p641.pin(staged_checkpoint)["sha256"])
            artifacts.atomic_create(self.directory / "ACTUAL_INVERSE.f64le", actual_inverse)
            artifacts.atomic_create(self.directory / "RESTORED.private.json.gz", restored)
            demand(restored == snapshot.checkpoint, "registered full gzip was not restored byte for byte")
            self._guard()
            self._write("CLOSE.intent.json", {"expected_acquisitions": {"acquire/p641": acquire}})
            closed = self.owner.close(expected_acquisitions={"acquire/p641": acquire})
            self._write("CLOSE.done.json", closed)
            demand(closed["closed"] is True and closed["active"] == [] and closed["blocked"] == [],
                   "original owner did not close")
            receipt = {"status": "FUNCTIONALLY_RESTORED", "request": request, "profile_sha256": expected,
                       "registered_profile_id": snapshot.profile_id, "model_revision": snapshot.model_revision,
                       "before": p641.pin(snapshot.checkpoint), "staged": p641.pin(staged_checkpoint),
                       "restored": p641.pin(restored), "before_network": p641.pin(old),
                       "actual_stage": p641.pin(actual_stage), "actual_inverse": p641.pin(actual_inverse),
                       "bridge": bridge, "forward_receipt": forward_receipt, "inverse_receipt": inverse_receipt,
                       "native_calls": 2, "lease_generation": lease["generation"], "lease": lease,
                       "closure": closed, "actual_stage_used_as_inverse_input": True,
                       "quality_evaluated": False, "live_model_revision_CAS": False, "production_adopt": False}
            self._write("DONE.json", receipt)
            return receipt
        except BaseException as error:
            return {"status": "UNKNOWN", "reason": "ORIGINAL_ATTEMPT_UNFINISHED", "error": str(error),
                    "original_owner": self.profile["owner"], "original_request": request, "replay_permitted": False}

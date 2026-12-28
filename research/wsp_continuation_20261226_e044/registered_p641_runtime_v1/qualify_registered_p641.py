"""Explicitly fake P641 service qualification; no HIA SDK or native execution.

The fake owner evaluates the unchanged p641.reference byte specification. These
are host transaction, provenance-check and failure-state tests, not a native
ABI, model-forward, model-quality, broker, or live revision-CAS qualification.
"""
import argparse
import copy
from fractions import Fraction
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import struct
import sys
import time


CASES = (
    "original_complete_generation_7", "fit_container_generation_uint64_max",
    "zero_program_identity", "cold_without_intent", "stale_checkpoint_sha",
    "stale_model_revision", "stale_profile_id", "corrupt_gzip",
    "wrong_before_network", "stage_outside_head147", "stage_nonfinite",
    "stage_over_radius", "source_copy_path", "source_hash_mismatch",
    "source_missing_binding", "kernel_hash_mismatch", "native_image_mismatch",
    "native_metadata_digest_mismatch", "native_abi_repin", "native_exports_repin",
    "service_identity_mismatch", "generation_zero", "generation_overflow",
    "generation_numeric", "generation_leading_zero", "owner_outside_namespace",
    "slot_outside_namespace", "registration_extra_field", "noncanonical_radius",
    "forward_ack_lost", "inverse_ack_lost", "close_ack_lost",
    "actual_stage_mismatch", "forward_buffer_metadata_mismatch",
    "forward_result_generation_mismatch", "inverse_buffer_mismatch",
    "owner_creation_ack_lost", "stage_changed_after_forward",
    "before_symlink", "before_hardlink")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def descriptor(path):
    path = Path(path).absolute()
    return {"path": str(path), **pin(path.read_bytes())}


def verify_descriptor(desc):
    raw = Path(desc["path"]).read_bytes()
    require(pin(raw) == {k: desc[k] for k in ("bytes", "sha256")}, "frozen source/input changed")
    return raw


def load_source(name, path):
    require(name not in sys.modules, "qualification module name already loaded")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    sys.dont_write_bytecode = True
    protocol_raw = args.protocol.read_bytes()
    protocol = json.loads(protocol_raw)
    require(protocol["case_names"] == list(CASES), "fixed case list differs")
    # Trusted qualification launcher validates all non-stdlib import sources
    # before the first target import, including the two transitive modules.
    for desc in protocol["source_files"].values():
        verify_descriptor(desc)
    sources = protocol["source_files"]
    require(descriptor(Path(__file__).absolute()) == sources["qualifier"], "qualifier source binding")
    require("weight_runtime" not in sys.modules, "worker package already imported")
    worker = Path(sources["native_p641_transaction"]["path"]).parent
    require(str(worker / "__init__.py") == sources["package_init"]["path"]
            and str(worker / "native_lifecycle.py") == sources["native_lifecycle"]["path"],
            "transitive worker source location differs")
    sys.path.insert(0, str(worker.parent))
    importlib.import_module("weight_runtime")
    codec = load_source("registered_e6", sources["registered_e6"]["path"])
    module = load_source("weight_runtime.registered_p641_transaction",
                         sources["registered_p641_transaction"]["path"])
    from weight_runtime import native_p641_transaction as old
    from weight_runtime import p641_words as words
    from weight_runtime.artifacts import PathPolicy
    from weight_runtime.errors import canonical, digest
    transaction = module.RegisteredP641Transaction
    require(set(transaction.__dict__) & {"__init__", "_guard", "_execute_locked",
            "_write", "_read", "_call", "execute", "detach"}
            == {"__init__", "_guard", "_execute_locked"}, "subclass override surface")
    for method in ("_write", "_read", "_call", "execute", "detach"):
        require(getattr(transaction, method) is getattr(old.P641Transaction, method),
                "original method not inherited: " + method)
    for name, loaded in module._loaded_modules().items():
        require(str(Path(loaded.__file__).absolute()) == sources[name]["path"], "loaded source path mismatch")
    started_wall, started_cpu = time.monotonic(), time.process_time()
    out = args.out.absolute()
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    inputs = out / "inputs"
    inputs.mkdir(mode=0o700)
    bases = {}
    radius = Fraction(protocol["radius"])
    for name, fixture in protocol["fixtures"].items():
        raw = verify_descriptor(fixture["checkpoint"])
        snapshot = codec.register_snapshot(raw, model_revision=fixture["model_revision"],
            expected_checkpoint_sha256=fixture["checkpoint"]["sha256"], maximum_radius=radius)
        checkpoint = inputs / (name + ".private.json.gz")
        checkpoint.write_bytes(raw)
        network = inputs / (name + ".f64le")
        network.write_bytes(snapshot.network)
        bases[name] = (snapshot, checkpoint, network)
    require(len(bases) == 2, "two distinct existing checkpoint containers required")

    class Store:
        def __init__(self):
            self.rows = {}

        def put(self, raw, kind, metadata):
            ref = {"id": "explicit-fake-" + str(len(self.rows)), **pin(raw)}
            self.rows[ref["id"]] = (raw, copy.deepcopy(metadata), kind, copy.deepcopy(ref))
            return ref

        def get(self, ref, kind=None):
            raw, meta, actual_kind, expected_ref = self.rows[ref["id"]]
            require(ref == expected_ref and (kind is None or kind == actual_kind), "fake store reference/kind")
            return raw, copy.deepcopy(meta)

    class Owner:
        def __init__(self, service, name, binding):
            self.service, self.name, self.binding = service, name, copy.deepcopy(binding)
            self.acquires, self.calls, self.closes = [], [], []

        def acquire(self, request_id, **request):
            p = self.service.profile
            require(request_id == "acquire/p641" and request == {
                "target_slot": p["target_slot"], "expected_generation": p["generation"],
                "expected_artifact": p["native_artifact"]}, "fake acquire binding")
            self.acquires.append(copy.deepcopy(request))
            self.lease = {"id": "explicit-fake-lease", "slot": p["target_slot"],
                          "generation": p["generation"], "artifact": p["native_artifact"]}
            return copy.deepcopy(self.lease)

        def invoke(self, acquire_request_id, request_id, function, arguments):
            require(acquire_request_id == "acquire/p641" and function == words.FUNCTION,
                    "fake invoke binding")
            require(request_id == ("native/forward" if not self.calls else "native/inverse")
                    and len(self.calls) < 2, "fake invocation order/cap")
            patch, payload = [bytes.fromhex(a["bytes_hex"]) for a in arguments]
            code, actual = words.reference(patch, payload)
            require(code == 0, "independent byte specification rejected patch")
            fault, p = self.service.fault, self.service.profile
            if fault == "actual_stage_mismatch" and request_id == "native/forward":
                actual = payload
            if fault == "inverse_buffer_mismatch" and request_id == "native/inverse":
                actual = payload
            buffers = []
            for index, raw in enumerate((patch, actual)):
                metadata = {"argument": index, "artifact": p["native_artifact"], "function": function,
                    "generation": p["generation"], "lease": self.lease["id"], "termination_confirmed": True}
                if fault == "forward_buffer_metadata_mismatch" and request_id == "native/forward" and index == 1:
                    metadata["lease"] = "different-fake-owner-lease"
                ref = self.service.store.put(raw, "invocation-buffer", metadata)
                buffers.append({"argument": index, "kind": "readbuf" if index == 0 else "mutbuf",
                                "byte_length": len(raw), "sha256": pin(raw)["sha256"], "artifact": ref})
            result = {"termination_confirmed": True, "status": "returned", "values": [0],
                      "generation": p["generation"], "artifact": p["native_artifact"], "buffers": buffers}
            if fault == "forward_result_generation_mismatch" and request_id == "native/forward":
                result["generation"] = "6"
            self.calls.append({"request_id": request_id, "input": payload, "output": actual,
                               "patch": patch, "result": copy.deepcopy(result)})
            if fault == "stage_changed_after_forward" and request_id == "native/forward":
                Path(p["stage_network"]["path"]).write_bytes(payload)
            if (fault, request_id) in (("forward_ack_lost", "native/forward"),
                                      ("inverse_ack_lost", "native/inverse")):
                raise RuntimeError("FAKE: byte effect retained, terminal acknowledgement lost")
            return result

        def close(self, *, expected_acquisitions):
            require(expected_acquisitions == {"acquire/p641": self.acquires[0]}, "same-owner exact close mapping")
            self.closes.append(copy.deepcopy(expected_acquisitions))
            if self.service.fault == "close_ack_lost":
                raise RuntimeError("FAKE: owner released, close acknowledgement lost")
            return {"closed": True, "active": [], "blocked": [], "state": "closed"}

    class Service:
        identities = {"fixture": "explicit-fake-reference-no-sdk-no-native-v1"}

        def __init__(self, fault):
            self.store, self.fault = Store(), fault
            self.owner_count, self.owned = 0, None
            metadata = {"signatures": {words.FUNCTION: {
                "abi": "hepta.hia.agent.borrowed-byte-snapshots.v1", "params": ["readbuf", "mutbuf"],
                "returns": ["u32"], "max_buffer_bytes": words.ABI_LIMIT}},
                "foreign_buffer_exports": [[words.FUNCTION, words.ABI_LIMIT]]}
            self.ref = self.store.put(b"EXPLICIT_FAKE_IMAGE_NOT_EXECUTABLE", "native", metadata)

        def owned_slot_leases(self, owner, binding):
            self.owner_count += 1
            require(self.owner_count == 1 and owner == self.profile["owner"]
                    and binding == {"profile_sha256": digest(self.profile), "profile": self.profile},
                    "fake owner identity and single creation")
            self.owned = Owner(self, owner, binding)
            if self.fault == "owner_creation_ack_lost":
                raise RuntimeError("FAKE: owner created, acknowledgement lost")
            return self.owned

    def write_blob(path, raw):
        path.write_bytes(raw)
        return descriptor(path)

    def counts(service):
        owner = service.owned
        return {"fake_owner_creations": service.owner_count,
                "fake_acquisitions": len(owner.acquires) if owner else 0,
                "fake_invocations": len(owner.calls) if owner else 0,
                "fake_close_attempts": len(owner.closes) if owner else 0}

    def fixture(label):
        root = out / label
        root.mkdir(mode=0o700)
        name = "fit_container" if label == "fit_container_generation_uint64_max" else "original_complete"
        snapshot, before_path, old_path = bases[name]
        stage = bytearray(snapshot.network)
        if label != "zero_program_identity":
            for index, delta in ((4128, Fraction(1, 1024)), (4177, Fraction(-1, 2048)), (4322, Fraction(1, 4096))):
                original_value = struct.unpack_from("<d", stage, index * 8)[0]
                struct.pack_into("<d", stage, index * 8, float(Fraction(original_value) + delta))
        stage = bytes(stage)
        service = Service(label)
        image, metadata = service.store.get(service.ref, kind="native")
        generation = str(2**64 - 1) if label == "fit_container_generation_uint64_max" else "7"
        profile = {"schema": module.PROFILE, "owner": "p641/registered/" + label,
            "source_files": {k: copy.deepcopy(sources[k]) for k in module.SOURCE_NAMES},
            "before_checkpoint": descriptor(before_path), "before_network": descriptor(old_path),
            "stage_network": write_blob(root / "stage.f64le", stage),
            "registration": {"layout": codec.LAYOUT, "model_revision": snapshot.model_revision,
                "checkpoint_sha256": snapshot.checkpoint_sha256,
                "maximum_radius": str(radius), "profile_id": snapshot.profile_id},
            "kernel_source": copy.deepcopy(protocol["kernel_source"]),
            "native_artifact": service.ref, "native_image": pin(image),
            "native_metadata_sha256": digest(metadata), "target_slot": "p641/registered/" + label,
            "generation": generation, "service_identity": copy.deepcopy(service.identities), "max_native_calls": 2}
        return root, service, profile, snapshot, stage

    constructor_rejects = {"source_missing_binding", "generation_zero", "generation_overflow",
        "generation_numeric", "generation_leading_zero", "owner_outside_namespace",
        "slot_outside_namespace", "registration_extra_field", "noncanonical_radius"}
    effects = {"forward_ack_lost": 1, "inverse_ack_lost": 2, "close_ack_lost": 2,
        "actual_stage_mismatch": 1, "forward_buffer_metadata_mismatch": 1,
        "forward_result_generation_mismatch": 1, "inverse_buffer_mismatch": 2,
        "owner_creation_ack_lost": 0, "stage_changed_after_forward": 1}
    successes = {"original_complete_generation_7", "fit_container_generation_uint64_max", "zero_program_identity"}
    reports = []
    for label in CASES:
        root, service, profile, snapshot, stage = fixture(label)
        registration = profile["registration"]
        if label == "stale_checkpoint_sha":
            registration["checkpoint_sha256"] = "0" * 64
        elif label == "stale_model_revision":
            registration["model_revision"] += "-stale"
        elif label == "stale_profile_id":
            registration["profile_id"] = "0" * 64
        elif label == "corrupt_gzip":
            corrupt = bytearray(snapshot.checkpoint)
            corrupt[-8] ^= 1
            profile["before_checkpoint"] = write_blob(root / "corrupt.private.json.gz", bytes(corrupt))
            registration["checkpoint_sha256"] = pin(corrupt)["sha256"]
        elif label == "wrong_before_network":
            wrong = bytearray(snapshot.network)
            wrong[0] ^= 1
            profile["before_network"] = write_blob(root / "wrong-before.f64le", bytes(wrong))
        elif label in ("stage_outside_head147", "stage_nonfinite", "stage_over_radius"):
            wrong = bytearray(stage)
            if label == "stage_outside_head147":
                wrong[0] ^= 1
            elif label == "stage_nonfinite":
                struct.pack_into("<Q", wrong, 4128 * 8, 0x7FF0000000000000)
            else:
                value = struct.unpack_from("<d", snapshot.network, 4128 * 8)[0]
                struct.pack_into("<d", wrong, 4128 * 8, float(Fraction(value) + radius + 1))
            profile["stage_network"] = write_blob(root / "stage.f64le", bytes(wrong))
        elif label == "source_copy_path":
            copied = root / "copied-errors.py"
            copied.write_bytes(Path(sources["errors"]["path"]).read_bytes())
            profile["source_files"]["errors"] = descriptor(copied)
        elif label == "source_hash_mismatch":
            profile["source_files"]["errors"]["sha256"] = "0" * 64
        elif label == "source_missing_binding":
            del profile["source_files"]["errors"]
        elif label == "kernel_hash_mismatch":
            profile["kernel_source"]["sha256"] = "0" * 64
        elif label == "native_image_mismatch":
            profile["native_image"]["sha256"] = "0" * 64
        elif label == "native_metadata_digest_mismatch":
            profile["native_metadata_sha256"] = "0" * 64
        elif label in ("native_abi_repin", "native_exports_repin"):
            raw, metadata, kind, ref = service.store.rows[service.ref["id"]]
            metadata = copy.deepcopy(metadata)
            if label == "native_abi_repin":
                metadata["signatures"][words.FUNCTION]["params"] = ["mutbuf", "mutbuf"]
            else:
                metadata["foreign_buffer_exports"].append(["unregistered_export", 16])
            service.store.rows[service.ref["id"]] = (raw, metadata, kind, ref)
            profile["native_metadata_sha256"] = digest(metadata)
        elif label == "service_identity_mismatch":
            profile["service_identity"] = {"fixture": "wrong-service"}
        elif label.startswith("generation_"):
            profile["generation"] = {"generation_zero": "0", "generation_overflow": str(2**64),
                "generation_numeric": 7, "generation_leading_zero": "07"}[label]
        elif label == "owner_outside_namespace":
            profile["owner"] = "p641/not-registered"
        elif label == "slot_outside_namespace":
            profile["target_slot"] = "p641/not-registered"
        elif label == "registration_extra_field":
            registration["unregistered"] = True
        elif label == "noncanonical_radius":
            registration["maximum_radius"] = "2/2"
        elif label == "before_symlink":
            link = root / "linked-before.private.json.gz"
            link.symlink_to(profile["before_checkpoint"]["path"])
            profile["before_checkpoint"] = descriptor(link)
        elif label == "before_hardlink":
            ordinary = root / "before-copy.private.json.gz"
            ordinary.write_bytes(snapshot.checkpoint)
            linked = root / "hardlinked-before.private.json.gz"
            os.link(ordinary, linked)
            profile["before_checkpoint"] = descriptor(linked)
        service.profile = copy.deepcopy(profile)
        roots = {str(out), str(Path(protocol["kernel_source"]["path"]).parent)}
        roots.update(str(Path(desc["path"]).parent) for desc in sources.values())
        policy = PathPolicy(sorted(roots), str(root / "artifacts"))
        journal = root / "journal"
        tx = None
        try:
            tx = transaction(service, policy, journal, profile, create=True)
        except Exception as exc:
            require(label in constructor_rejects, "unexpected constructor rejection: " + label + ": " + str(exc))
            require(counts(service)["fake_owner_creations"] == 0, "rejected profile created an owner")
            reports.append({"case": label, "passed": True, "status": "CONSTRUCTOR_REJECTED",
                            "error_type": type(exc).__name__, **counts(service)})
            continue
        require(label not in constructor_rejects, "invalid constructor profile admitted: " + label)
        expected = digest(profile)
        try:
            if label == "cold_without_intent":
                tx.detach()
                tx = transaction(service, policy, journal, profile, create=False)
            result = tx.execute("original-fixed-key", expected_profile_sha256=expected)
            first_counts = counts(service)
            if label in successes:
                require(result["status"] == "FUNCTIONALLY_RESTORED", "success fixture did not restore: " + label)
                require(first_counts == {"fake_owner_creations": 1, "fake_acquisitions": 1,
                    "fake_invocations": 2, "fake_close_attempts": 1}, "success fake lifecycle count")
                require((journal / "RESTORED.private.json.gz").read_bytes() == snapshot.checkpoint,
                        "full original gzip not restored")
                calls = service.owned.calls
                require(calls[0]["input"] == snapshot.network and calls[0]["output"] == stage
                        and calls[1]["input"] == calls[0]["output"]
                        and calls[1]["output"] == snapshot.network, "actual stage/inverse byte chain")
                require(result["actual_stage_used_as_inverse_input"] is True
                        and result["lease_generation"] == profile["generation"]
                        and result["model_revision"] == snapshot.model_revision,
                        "generation and registered revision binding")
                require(all(result[field] is False for field in
                    ("quality_evaluated", "live_model_revision_CAS", "production_adopt")), "scope flags elevated")
                if label == "zero_program_identity":
                    require((journal / "ACTUAL_STAGE.private.json.gz").read_bytes() == snapshot.checkpoint
                            and result["bridge"]["unchanged_container_passthrough"], "zero gzip identity")
                same = tx.execute("original-fixed-key", expected_profile_sha256=expected)
                require(same["status"] == "HISTORICAL_RECEIPT" and same["current_model_state_asserted"] is False,
                        "success replay must be historical only")
            elif label in effects:
                require(result["status"] == "UNKNOWN" and result["replay_permitted"] is False,
                        "partial fake effect must remain UNKNOWN: " + label)
                require(first_counts["fake_owner_creations"] == 1
                        and first_counts["fake_invocations"] == effects[label], "partial effect count differs")
                require((journal / "INTENT.json").exists() and not (journal / "DONE.json").exists(),
                        "partial effect intent/done distinction")
                same = tx.execute("original-fixed-key", expected_profile_sha256=expected)
                expected_status = "NOT_EVALUATED" if label == "stage_changed_after_forward" else "UNKNOWN"
                require(same["status"] == expected_status and same["new_native_calls"] == 0,
                        "unfinished original key re-executed")
            else:
                reason = "COLD_BOOT_INSPECT_ONLY" if label == "cold_without_intent" else "PROFILE_OR_INPUT_CHANGED"
                require(result["status"] == "NOT_EVALUATED" and result["reason"] == reason,
                        "preflight/cold refusal differs: " + label)
                require(first_counts == {"fake_owner_creations": 0, "fake_acquisitions": 0,
                    "fake_invocations": 0, "fake_close_attempts": 0}, "preflight refusal reached a fake owner")
                require(not (journal / "INTENT.json").exists(), "preflight refusal published an execution intent")
            if label in successes or label in effects:
                changed_key = tx.execute("different-key", expected_profile_sha256=expected)
                require(changed_key["status"] == "NOT_EVALUATED" and changed_key["new_native_calls"] == 0,
                        "new key reused original session")
                tx.detach()
                tx = transaction(service, policy, journal, profile, create=False)
                cold = tx.execute("original-fixed-key", expected_profile_sha256=expected)
                expected_status = ("HISTORICAL_RECEIPT" if label in successes else
                    "NOT_EVALUATED" if label == "stage_changed_after_forward" else "UNKNOWN")
                require(cold["status"] == expected_status and cold["new_native_calls"] == 0,
                        "cold re-open executed old intent")
                require(counts(service) == first_counts, "replay/cold path added owner, call or close")
            call_words = []
            if service.owned:
                call_words = [{"request_id": call["request_id"], "actual_input": pin(call["input"]),
                    "actual_output": pin(call["output"]), "patch": pin(call["patch"])}
                    for call in service.owned.calls]
            reports.append({"case": label, "passed": True, "status": result["status"],
                "reason": result.get("reason"), "checkpoint": pin(snapshot.checkpoint),
                "registered_profile_id": snapshot.profile_id, "kernel_generation": profile["generation"],
                "model_revision": snapshot.model_revision, "fake_byte_effects": call_words, **first_counts})
        finally:
            tx.detach()
    for desc in sources.values():
        verify_descriptor(desc)
    require(len(reports) == len(CASES), "incomplete fixed qualification case set")
    total_bytes = sum(p.stat().st_size for p in out.rglob("*") if p.is_file() and not p.is_symlink())
    require(total_bytes <= protocol["limits"]["completed_artifact_bytes"], "completed fixture output budget exceeded")
    result = {"schema": "hepta.registered-p641-explicit-fake-qualification.v1", "status": "PASS",
        "protocol": pin(protocol_raw), "case_count": len(reports), "cases": reports,
        "original_methods_inherited": ["_write", "_read", "_call", "execute", "detach"],
        "source_pins": {k: {f: v[f] for f in ("bytes", "sha256")} for k, v in sources.items()},
        "total_fake_invocations": sum(row["fake_invocations"] for row in reports),
        "actual_native_calls": 0, "actual_Core_calls": 0, "Actor_calls": 0, "fits": 0, "worlds": 0,
        "live_model_revision_CAS": False, "production_adopt": False,
        "scope": "explicit fake byte-reference service; no native arithmetic, Actor or quality claim",
        "CPU_seconds": time.process_time() - started_cpu, "wall_seconds": time.monotonic() - started_wall,
        "peak_RSS_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "fixture_bytes_before_result": total_bytes,
        "limits_observed": {"CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "AS": list(resource.getrlimit(resource.RLIMIT_AS)), "FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0)}}
    result_raw = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    require(total_bytes + len(result_raw) <= protocol["limits"]["completed_artifact_bytes"], "result output budget exceeded")
    with (out / "RESULT.json").open("xb") as stream:
        stream.write(result_raw)
    print(json.dumps({k: result[k] for k in ("status", "case_count", "total_fake_invocations", "CPU_seconds",
        "wall_seconds", "peak_RSS_KiB", "actual_native_calls", "Actor_calls")}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()

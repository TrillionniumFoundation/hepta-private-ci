# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""One actual retained HIA preflight result, not a caller acceptance flag.

The fixed Python source authenticates the original complete checkpoint, center,
code lease and captured buffers. The unchanged qualified native Core computes
finite/protected/exact-square checks. This is not a hostile-Python sandbox.
No reference_certificate/oracle is imported or called here.
"""
from hashlib import sha256
from pathlib import Path
import os
import struct
import threading

from bounded_backend import BudgetBackend
from owner_metadata_v2 import OwnerRejected, wire
from cost_owner import freeze
from rn32_target012_binding_v11 import PinnedRN32Endpoint
from target012_binding_v1 import model, network_bytes, digest, require
from whole_f64_joint_owner_v1 import actual_need, after_dispatch
import preflight_contract_v12 as layout
import preflight_transaction_contract_v13 as contract


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def decode_confirmed_certificate(raw, status):
    """Parse actual captured bytes. Never infer success from a digest alone."""
    actual_need(type(raw) is bytes and len(raw) == 640
                and type(status) is int and status in (0, 1, 2, 3, 4, 6, 7),
                "missing, malformed or unknown native preflight return")
    if status in (1, 2):
        actual_need(raw == b"\xa5" * 640, "extent/header rejection changed certificate")
        return {"passed": False, "status": status, "norm_computed": False}
    h = struct.unpack_from("<14Q", raw)
    actual_need(h[:3] == (layout.CERT_MAGIC, 1, status)
                and h[7:10] == (66, 2148, 4224) and h[12:] == (0, 0),
                "native certificate profile/header differs")
    total = int.from_bytes(raw[112:], "little")
    actual_need(total < 1 << 4206, "actual147-limb total exceeds proven finite bound")
    actual_need(0 <= h[3] <= 4324 and 0 <= h[4] <= 4177
                and 0 <= h[5] <= 147 and 0 <= h[6] <= 147,
                "native scan counts outside fixed profile")
    if status == 7:
        raise RuntimeError("native internal carry/borrow failure; no qualification or write authority")
    if status in (0, 6):
        actual_need(h[3:7] == (4324, 4177, 147, 147),
                    "full native finite/protected/norm scans required")
        if status == 0:
            actual_need(h[10:12] == (0, (1 << 64) - 1) and total <= layout.THRESHOLD,
                        "native pass conflicts with its full exact integer output")
        else:
            actual_need(total > layout.THRESHOLD and h[10] == 7
                        and h[11] == ((total ^ layout.THRESHOLD).bit_length() - 1) // 16,
                        "native radius failure conflicts with exact output")
        return {"passed": status == 0, "status": status, "norm_computed": True,
                "square_integer_units": str(total), "square_scale_denominator_bits": 2148,
                "threshold_integer_units": str(layout.THRESHOLD)}
    actual_need(total == 0 and h[6] == 0, "early native rejection has no norm")
    if status == 3:
        actual_need((h[10] == 1 and h[11] == h[3] < 4324 and h[5] == 0)
                    or (h[10] == 3 and h[3:5] == (4324, 4177) and h[11] == h[5] < 147),
                    "finite rejection location differs")
    else:
        actual_need(status == 4 and h[10] == 2 and h[11] == h[3] < 4324 and h[5] == 0,
                    "protected rejection location differs")
    return {"passed": False, "status": status, "norm_computed": False,
            "failure_kind": h[10], "failure_index": h[11]}


class NativeQ147Preflight:
    """Fixed same-service retained lease and internally built complete image."""
    def __init__(self, backend, lease, *, binder, container_scope):
        require(type(backend) is BudgetBackend and type(binder) is PinnedRN32Endpoint,
                "E_V13_TYPES", "exact captured-buffer backend and pinned original endpoint")
        self.backend, self.binder = backend, binder
        self.scope = binder.validate_scope(container_scope)
        self._lease = freeze(lease)
        self._called = False
        self._check_origin("construction")
        self._image = layout.pack_original_center_image(
            network_bytes(model(binder.parent)), network_bytes(model(binder.candidate)), binder.parent_q)
        require(len(self._image) == layout.INPUT_BYTES
                and pin(binder.parent_q)["sha256"] == layout.ORIGINAL_CENTER_SHA256,
                "E_V13_CENTER", "complete original E6 center; never candidate-as-center")
        self._binding = {
            "schema": "hepta.wsp.same-owner-native-q147-preflight-binding.v13",
            "lease": self._lease, "core_sha256": contract.CORE_SHA256,
            "native_sha256": contract.NATIVE_SHA256, "function": contract.ENTRY,
            "signature": contract.SIGNATURE, "installation": contract.INSTALLATION,
            "container_scope_sha256": digest(wire(self.scope)),
            "original_parent": pin(binder.parent), "candidate": pin(binder.candidate),
            "original_center": pin(binder.parent_q), "complete_image": pin(self._image),
            "source_identity_and_center_authentication": "host-bound",
            "native_computation": "finite/protected/exact-Q147-square-integer",
            "borrowed_snapshots": ["readbuf", "mutbuf", "mutbuf"],
            "selector_requirement": "absent; actual selected/active owner None",
            "quality_qualified": False, "production_applied": False,
        }

    @property
    def binding(self):
        return freeze(self._binding)

    def _check_origin(self, label):
        from hepta import hia_native_byte_abi as abi
        from hepta import hia_byte_wrapper_selection as selection
        from hepta import hia_agent_service as service_module
        from hepta.hia_agent_contract import installation_manifest
        require(threading.current_thread() is threading.main_thread()
                and threading.active_count() == 1, "E_V13_SELECTION", "single controller selection")
        require(all(name not in os.environ for name in contract.REQUIRED_ABSENT_SELECTORS),
                "E_V13_SELECTION", "selector must remain absent; no fallback/override")
        for module in (abi, selection, service_module):
            name = module.__name__.rsplit(".", 1)[-1]
            require(sha256(Path(module.__file__).read_bytes()).hexdigest()
                    == contract.PRIMARY_MODULE_PINS[name],
                    "E_V13_SOURCE", "actual loaded source must match fixed qualified epoch")
        require(selection.selected_byte_wrapper(vars(abi)) is None
                and selection.active_byte_wrapper() is None
                and selection.native_implementation_identity(vars(abi)) == b""
                and installation_manifest() == contract.INSTALLATION,
                "E_V13_SELECTION", "actual reference wrapper and exact installation")
        service = self.backend.service
        require(type(service) is service_module.HIAAgentService
                and service.identities == contract.INSTALLATION
                and all(getattr(service, field) is None for field in contract.DEFAULT_SERVICE_COMPONENTS),
                "E_V13_AUTHORITY", "same ordinary fixed service authority")
        retained = service._lease(self._lease)
        require(wire(retained) == wire(self._lease),
                "E_V13_LEASE", "only original active owner-retained lease")
        raw, metadata, program = service._native(retained["artifact"])
        require(len(raw) == contract.NATIVE_BYTES and digest(raw) == contract.NATIVE_SHA256
                and metadata["core_sha256"] == program.sha256 == contract.CORE_SHA256
                and metadata["output_kind"] == "shared"
                and metadata["signatures"] == {contract.ENTRY: contract.SIGNATURE}
                and metadata.get("foreign_buffer_exports") == [[contract.ENTRY, 70424]],
                "E_V13_CODE", "qualified full native/Core/signature, not caller digest")
        return {"label": label, "installation": contract.INSTALLATION,
                "lease": retained, "actual_native": pin(raw), "context": metadata["context"],
                "selected_owner": None, "active_owner": None, "native_identity_hex": ""}

    def bind_request(self, before, edits, scope):
        require(wire(scope) == wire(self.scope) and before == self.binder.parent
                and wire(edits) == wire(self.binder.edits()),
                "E_V13_INPUT", "same owner full parent and complete147 write set")
        require(pin(self._image) == self._binding["complete_image"],
                "E_V13_INPUT", "frozen original complete image changed")
        return {"binding": self.binding, "input": pin(self._image)}

    def invoke_once(self):
        # The cost owner persists its original intent and cap before entering.
        require(self._called is False, "E_V13_REPLAY", "one retained preflight attempt only")
        self._called = True
        before_origin = after_dispatch(self._check_origin, "before_native")
        arguments = [
            {"bytes_hex": self._image.hex()},
            {"byte_length": 640, "fill_byte": 165},
            {"byte_length": 8192, "fill_byte": 90},
        ]
        actual = after_dispatch(self.backend.invoke, self._lease, contract.ENTRY, arguments)
        actual_need(actual.get("termination_confirmed") is True
                    and actual.get("status") == "returned"
                    and wire(actual.get("artifact")) == wire(self._lease["artifact"])
                    and wire(actual.get("generation")) == wire(self._lease["generation"]),
                    "actual preflight termination/lease/ABI return unconfirmed")
        snapshots = actual.get("buffers")
        actual_need(type(snapshots) is list and len(snapshots) == 3
                    and [row.get("argument") for row in snapshots] == [0, 1, 2]
                    and [row.get("kind") for row in snapshots] == ["readbuf", "mutbuf", "mutbuf"],
                    "three actual owner-retained nonalias byte snapshots")
        image, certificate, workspace = [
            after_dispatch(self.backend.read, row["artifact"]) for row in snapshots]
        actual_need(image == self._image and len(certificate) == 640 and len(workspace) == 8192,
                    "actual full input unchanged and exact output/work extents")
        values = actual.get("values")
        actual_need(type(values) is list and len(values) == 1 and type(values[0]) is int,
                    "actual single u32 native result")
        gate = decode_confirmed_certificate(certificate, values[0])
        if values[0] in (1, 2):
            actual_need(workspace == b"\x5a" * 8192, "early extent/header rejection changed scratch")
        after_origin = after_dispatch(self._check_origin, "after_native")
        return {
            "schema": "hepta.wsp.owner-observed-native-q147-preflight.v13",
            "binding": self.binding, "gate": gate,
            "actual_invocation": actual,
            "complete_image": pin(image), "complete_certificate": pin(certificate),
            "complete_workspace": pin(workspace),
            "native_raw_certificate_words_recovered": True,
            "actual_origins": [before_origin, after_origin],
            "center_and_source_authentication_remains_host_side": True,
            "reference_oracle_called": False,
            "fresh_quality_evaluated": False, "quality_qualified": False,
            "production_applied": False,
        }


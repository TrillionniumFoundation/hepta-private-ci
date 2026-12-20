"""Snapshot owner-bound external states for one frozen native LS method.

Unlabelled serving events are rejected, never converted into supervision. This
profile captures a historical job; it neither consumes observations nor grants
qualification. Later adoption must still validate the current exact frontier.
"""

import hashlib
import json
import struct
from dataclasses import asdict
from pathlib import Path

from .component_types import (
    CellError,
    ComponentIdentity,
    Partition,
    _bounded_json,
    digest,
)
from .native_parameter_observations import (
    MAX_OBSERVATIONS,
    NativeObservationManifest,
    _reference,
)
from .native_temporal_parameters import KERNEL, NativeTemporalParameters
from .population_session import _load

LIBRARY_SHA256 = "7e89c44cc7610a9b27398a2e395bf06cb3e80efa32be7bffc9362e2805501356"
RUNTIME_SHA256 = "2a2fde0fcd32f496b76ca97b430fd1e71828b43040ce1604c48855d64af0fa81"
TOOL_NAME = "hia:native-parameter-fit"
REQUEST_SCHEMA = "hepta.native-fit-request.v1"
MAX_REQUEST_BYTES = 524288
MAX_REQUESTS = 64


def require(condition, message):
    if not condition:
        raise CellError(message)


def method_record():
    """Exact learner source, transport, library, and ABI determine reuse."""
    directory = Path(__file__).resolve().parent
    return {
        "schema": "hepta.native-fit-method.v1",
        "learner": "owner-external-state-wide-ls-q8.v1",
        "implementation_sources": {
            name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
            for name in ("native_fit_requests.py", "native_fit_attempts.py")
        },
        "runtime_sha256": RUNTIME_SHA256,
        "library_sha256": LIBRARY_SHA256,
        "abi": "f0:3*(ptr,len);source-iiiiHhh;workspace-QHhI;output-80.v1",
        "arithmetic": "wide-integer-LS;Q8-nearest-ties-positive;project-fixed-box.v1",
        "scope": "one shared two-coordinate block; no learned optimizer state",
    }


def check_row(row, index):
    require(
        type(row) is dict and set(row) == {"index", "H", "Z", "T", "U"},
        "external observation schema",
    )
    require(type(row["index"]) is int and row["index"] == index, "row order")
    require(type(row["T"]) is int and 0 <= row["T"] <= 512, "native Q8 time")
    for name in ("H", "Z", "U"):
        values = row[name]
        require(
            type(values) is list
            and len(values) == 2
            and all(type(v) is int for v in values),
            "two exact integer coordinates required",
        )
        require(
            all(abs(v) <= 4096 for v in values)
            if name == "U"
            else sum(v * v for v in values) <= (8 * 2**24) ** 2,
            "external observation exceeds the frozen native profile",
        )


def _external_rows(owner, source, epoch, references):
    sessions, observations = {}, []
    for reference in references:
        member = owner.db.execute(
            "SELECT request FROM population_session_members WHERE partition=?",
            (reference.partition,),
        ).fetchone()
        require(member is not None, "state supervision needs its original session")
        request_id = member["request"]
        if request_id not in sessions:
            session = _load(owner.db, request_id, owner.population_plan)
            payload = session["payload"]
            require(
                type(payload) is dict
                and payload.get("schema")
                == "hepta.native-external-state-observations.v1"
                and type(payload.get("external_observations")) is dict,
                "unlabelled serving events cannot be fitted as external states",
            )
            trajectory = payload["external_observations"]
            rows = trajectory.get("rows")
            require(
                type(rows) is list and 1 <= len(rows) <= MAX_OBSERVATIONS,
                "bounded external trajectory required",
            )
            previous = trajectory.get("initial_state_q24")
            for index, row in enumerate(rows):
                check_row(row, index)
                require(row["H"] == previous, "external trajectory continuity")
                previous = row["Z"]
            sessions[request_id] = session
        session = sessions[request_id]
        raw = owner.db.execute(
            "SELECT payload,receipt FROM intents WHERE partition=? AND request=?",
            (reference.partition, reference.request),
        ).fetchone()
        payload, receipt = json.loads(raw["payload"]), json.loads(raw["receipt"])
        event = payload.get("event")
        require(
            payload.get("operation") == "observe"
            and type(event) is dict
            and type(event.get("cursor")) is int,
            "actual observed events required",
        )
        index = event["cursor"]
        rows = session["payload"]["external_observations"]["rows"]
        require(
            0 <= index < len(rows) and reference.request == f"observation:{index:03d}",
            "observation ID differs from external row",
        )
        row, binding = rows[index], session["bindings"]["pred"]
        clock = binding["execution_binding"]["contract"]
        require(
            binding["identity_digest"] == source.component_identity.digest
            and binding["logical_epoch"] == epoch
            and receipt["session"]
            == {"request_id": request_id, "session_digest": session["session_digest"]}
            and receipt["identity_digest"] == source.component_identity.digest
            and receipt["state_applied"] is True,
            "external labels lost their original source/request binding",
        )
        require(
            event["clock_identity"]
            == [clock[k] for k in ("owner_id", "clock_domain", "boot_id")]
            and event["values"] == [v / 4096 for v in row["U"]]
            and receipt["output"]["step_ticks_q8"] == row["T"]
            and receipt["output"]["available_us"] == event["available_us"],
            "external time/drive differs from actual owner input",
        )
        observations.append([*row["H"], *row["Z"], row["T"], *row["U"]])
    return observations


def capture_request(owner, target, method):
    """Called inside the transaction that persists this immutable fit job."""
    require(owner.db.in_transaction, "fit snapshot requires its owner transaction")
    require(
        type(target) is Partition and owner.population_plan is not None,
        "planned target required",
    )
    policy, spec = owner._population, owner.population_plan.spec(target)
    require(
        spec.cell_id == "pred"
        and spec.kernel == KERNEL
        and spec.trainable == "coefficients_q8",
        "only the native parameter PRED profile may be fitted",
    )
    current = owner.db.execute(
        "SELECT * FROM population_current WHERE cell_id=?", (spec.cell_id,)
    ).fetchone()
    active = owner.db.execute(
        "SELECT epoch FROM population_partitions WHERE partition=?", (target.digest,)
    ).fetchone()
    require(
        current is not None and active is not None and current["bundle"] is not None,
        "native target is not retained",
    )
    source = NativeTemporalParameters.from_record(json.loads(current["bundle"]))
    identity = ComponentIdentity(**json.loads(current["identity"]))
    require(
        identity == source.component_identity
        and current["epoch"] == active["epoch"]
        and json.loads(owner._cell(target)["identity"]) == asdict(identity),
        "fit target belongs to a stale source frontier",
    )
    observed = sorted(policy.observations(spec.cell_id, identity, current["epoch"]))
    require(
        spec.min_observations <= len(observed) <= MAX_OBSERVATIONS,
        "bounded complete unused observations required",
    )
    refs = tuple(_reference(owner.db, part, request) for part, request in observed)
    dataset = {
        "schema": "hepta.native-fit-owner-dataset.v1",
        "source_identity": identity.digest,
        "references_digest": digest([r.record() for r in refs]),
        "observations": _external_rows(owner, source, current["epoch"], refs),
    }
    manifest = NativeObservationManifest(
        policy.plan.digest,
        spec.cell_id,
        source.digest(),
        identity.digest,
        current["epoch"],
        digest(dataset),
        refs,
    )
    return {
        "schema": REQUEST_SCHEMA,
        "source": source.record(),
        "source_identity": identity.digest,
        "manifest": manifest.record(),
        "dataset": dataset,
        "method": method,
    }


def request_key(record):
    source = NativeTemporalParameters.from_record(record["source"])
    manifest = NativeObservationManifest.from_record(record["manifest"])
    require(
        record["schema"] == REQUEST_SCHEMA
        and source.component_identity.digest
        == record["source_identity"]
        == manifest.source_identity
        and source.digest() == manifest.source_artifact
        and digest(record["dataset"]) == manifest.dataset,
        "fit request source and complete manifest differ",
    )
    dataset = record["dataset"]
    require(
        dataset["schema"] == "hepta.native-fit-owner-dataset.v1"
        and dataset["source_identity"] == manifest.source_identity
        and dataset["references_digest"] == digest([r.record() for r in manifest.rows])
        and len(dataset["observations"]) == len(manifest.rows),
        "fit dataset differs from its complete original observation references",
    )
    return digest(
        {
            "schema": REQUEST_SCHEMA,
            "source_identity": manifest.source_identity,
            "source_artifact": manifest.source_artifact,
            "population_digest": manifest.population_digest,
            "logical_epoch": manifest.logical_epoch,
            "manifest_digest": manifest.digest(),
            "method_digest": digest(record["method"]),
        }
    )


def native_buffers(record):
    request_key(record)
    source = NativeTemporalParameters.from_record(record["source"])
    rows = record["dataset"]["observations"]
    require(
        len(rows) == len(record["manifest"]["rows"]),
        "every bound observation must be fitted",
    )
    return (
        b"".join(struct.pack("<iiiiHhh", *row) for row in rows),
        struct.pack("<QHhI", len(rows), source.lambda_q8, source.omega_q8, 1),
    )


def encode_request(record):
    return _bounded_json(record, MAX_REQUEST_BYTES)

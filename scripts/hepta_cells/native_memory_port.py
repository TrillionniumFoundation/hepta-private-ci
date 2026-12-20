"""POSIX research HostToolPort for a pinned HIA Q12 memory qualification owner.

This freezes a deterministic native operator, not a learned MEM conversion or
serving admission. The unchanged adapter uses POSIX flock/fsync. Native child
wall time is retained separately from the complete Python owner invocation.
"""

from contextlib import closing
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3
import struct

from . import native_memory_operations as adapter
from .component_types import (
    Budget,
    CellError,
    ComponentIdentity,
    Partition,
    _bounded_json,
    _hex,
    _token,
    digest,
)
from .deterministic import ToolCell, ToolInvocation, ToolReply


TOOL_NAME = "hepta:memory:q12"
CAPS = {
    "driver": 256 << 20,
    "model.bin": 1116248,
    "manifest.json": 32768,
    "build-evidence.json": 4 << 20,
}


def require(value, message):
    if not value:
        raise CellError(message)


class NativeMemoryArtifacts:
    """An immutable descriptor computed before binding the ToolCell caller ID."""

    def __init__(self, binary, model, manifest, build_evidence):
        self.paths = dict(
            zip(
                CAPS,
                (Path(p).resolve() for p in (binary, model, manifest, build_evidence)),
            )
        )
        raw = {
            name: adapter.bounded(path, CAPS[name]) for name, path in self.paths.items()
        }
        files = {name: adapter.sha(data) for name, data in raw.items()}
        require(len(raw["model.bin"]) >= 24, "short native artifact")
        magic, version, n, h, bits, scale, count = struct.unpack(
            "<8sHHHHII", raw["model.bin"][:24]
        )
        require(
            (magic, version, scale) == (b"HMCELL3\0", 1, 4096)
            and 1 <= n <= 512
            and 1 <= h <= 1024
            and 1 <= bits <= 32
            and count == (n + 1) * h + (h + 1) * bits
            and len(raw["model.bin"]) == 24 + 2 * count,
            "native model shape/profile differs",
        )
        metadata = json.loads(raw["manifest.json"])
        require(
            metadata.get("schema") == "hepta.memory.native-model.v1"
            and metadata.get("weights_sha256") == files["model.bin"]
            and [
                metadata.get(k)
                for k in ("input_dimension", "hidden_width", "output_bits")
            ]
            == [n, h, bits],
            "native manifest differs",
        )
        evidence = json.loads(raw["build-evidence.json"])
        rows = [
            r
            for r in evidence["stages"]
            if r.get("profile") == "native"
            and r.get("exit_code") == 0
            and r.get("binary_sha256") == files["driver"]
        ]
        require(len(rows) == 1, "one matching measured native build is required")
        profile = rows[0]["descriptor"]
        require(
            profile.get("schema") == "hepta.memory.driver-profile.v1"
            and profile.get("driver_profile") == "hia-native"
            and profile.get("runtime_sha256") == files["driver"]
            and profile.get("serving_admission") is False
            and profile.get("operation_id_replay") is False,
            "native build profile differs",
        )
        _hex(profile["numeric_profile_sha256"])
        self._descriptor = _bounded_json(
            dict(
                schema="hepta.cell.native-memory-artifacts.v1",
                files=files,
                shape=[n, h, bits],
                profile=profile,
                adapter_sha256=adapter.sha(Path(adapter.__file__).read_bytes()),
                port_sha256=adapter.sha(Path(__file__).read_bytes()),
                product_base_commit=adapter.PRODUCT_COMMIT,
                compiler_commit=adapter.COMPILER_COMMIT,
                scope="synthetic qualification artifact; host-retained provenance, no serving authority or learning claim",
            )
        )

    @property
    def descriptor(self):
        return json.loads(self._descriptor)

    def verify_files(self):
        require(
            {n: adapter.sha(adapter.bounded(p, CAPS[n])) for n, p in self.paths.items()}
            == self.descriptor["files"],
            "pinned original artifacts changed",
        )
        require(
            adapter.sha(Path(adapter.__file__).read_bytes())
            == self.descriptor["adapter_sha256"]
            and adapter.sha(Path(__file__).read_bytes())
            == self.descriptor["port_sha256"],
            "adapter/port source changed",
        )


class NativeMemoryPort:
    """One host capability for one partition/epoch; readback cannot enroll or run."""

    def __init__(
        self, artifacts, native_root, owner_database, partition, epoch, budget
    ):
        require(
            type(partition) is Partition
            and type(budget) is Budget
            and type(epoch) is int
            and epoch >= 0,
            "invalid owner scope",
        )
        require(
            0 < budget.max_elapsed_ms <= 120000,
            "native child deadline exceeds adapter envelope",
        )
        self.artifacts, self.partition, self.epoch, self.budget = (
            artifacts,
            partition,
            epoch,
            budget,
        )
        self.owner_database = Path(owner_database).resolve()
        self.store = Path(native_root).resolve() / (partition.digest + ":" + str(epoch))
        self.tool_digest = digest(
            ["hepta.native-memory-capability.v1", artifacts.descriptor]
        )
        self.caller_component_digest = None

    def bind(self, caller_component_digest):
        _hex(caller_component_digest)
        require(self.caller_component_digest is None, "caller binding is immutable")
        self.caller_component_digest = caller_component_digest

    def _validate(self, invocation):
        require(
            type(invocation) is ToolInvocation, "native port requires ToolInvocation"
        )
        _token(invocation.request_id)
        require(
            invocation.tool_name == TOOL_NAME
            and invocation.tool_digest == self.tool_digest
            and invocation.partition_digest == self.partition.digest
            and invocation.component_digest == self.caller_component_digest
            and type(invocation.epoch) is int
            and invocation.epoch == self.epoch,
            "native caller/tool/partition/epoch differs",
        )
        require(
            type(invocation.max_work_units) is int
            and invocation.max_work_units == self.budget.max_work_units
            and type(invocation.deadline_ms) is int
            and invocation.deadline_ms == self.budget.max_elapsed_ms,
            "native invocation budget differs",
        )
        arguments = invocation.arguments
        require(
            type(arguments) is dict and set(arguments) == {"features_q12"},
            "native memory requires only features_q12",
        )
        values, shape = arguments["features_q12"], self.artifacts.descriptor["shape"]
        require(
            type(values) is list
            and len(values) == shape[0]
            and all(type(v) is int and -4096 <= v <= 4096 for v in values),
            "invalid Q12 features",
        )
        require(
            invocation.max_work_units >= adapter.work_units(shape),
            "native two-prediction work exceeds budget before execution",
        )
        expected = digest(
            [
                self.partition.digest,
                invocation.request_id,
                self.caller_component_digest,
                TOOL_NAME,
                self.tool_digest,
                arguments,
                self.epoch,
                self.budget.max_work_units,
                self.budget.max_elapsed_ms,
                None,
            ]
        )
        require(
            invocation.operation_id == expected,
            "operation identity differs; native memory has no retrieval view",
        )
        with closing(
            sqlite3.connect(self.owner_database.as_uri() + "?mode=ro", uri=True)
        ) as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM intents WHERE partition=? AND request=?",
                (self.partition.digest, invocation.request_id),
            ).fetchone()
            require(
                row is not None
                and row["status"] == "pending"
                and row["generation"] == self.epoch
                and ComponentIdentity(**json.loads(row["identity"])).digest
                == self.caller_component_digest
                and json.loads(row["payload"]) == arguments
                and json.loads(row["budget"]) == asdict(self.budget)
                and json.loads(row["view"]) is None,
                "original owner invocation binding is unavailable or differs",
            )
            require(
                row["fingerprint"]
                == digest(
                    [
                        self.caller_component_digest,
                        self.epoch,
                        row["payload"],
                        row["view"],
                        row["budget"],
                    ]
                ),
                "original owner invocation fingerprint differs",
            )

    def _identity(self):
        identity, expected = (
            adapter.load_identity(self.store),
            self.artifacts.descriptor,
        )
        native = identity["native"]
        require(
            identity["caller_component_digest"] == self.caller_component_digest
            and native["partition_digest"] == self.partition.digest
            and native["epoch"] == self.epoch
            and native["files"] == expected["files"]
            and native["descriptor"] == expected["profile"]
            and native["shape"] == expected["shape"]
            and native["adapter_sha256"] == expected["adapter_sha256"]
            and native["product_base_commit"] == expected["product_base_commit"]
            and native["compiler_commit"] == expected["compiler_commit"],
            "enrolled native identity differs",
        )
        require(
            all(
                adapter.sha(adapter.bounded(self.store / n, CAPS[n])) == value
                for n, value in expected["files"].items()
            ),
            "enrolled original bytes changed",
        )
        return identity

    def _request(self, invocation, identity):
        return dict(
            operation_id=invocation.operation_id,
            request_id=invocation.request_id,
            partition_digest=self.partition.digest,
            epoch=self.epoch,
            native_component_digest=identity["native_component_digest"],
            caller_component_digest=self.caller_component_digest,
            features_q12=invocation.arguments["features_q12"],
            wall_budget_seconds=invocation.deadline_ms / 1000,
            logical_work_budget=invocation.max_work_units,
        )

    def _reply(self, observation, invocation, identity, elapsed=None):
        require(
            observation["state"] == "completed",
            "native operation has no complete retained result",
        )
        receipt = observation["receipt"]
        require(
            receipt["request"] == self._request(invocation, identity)
            and receipt["caller_component_digest"] == self.caller_component_digest
            and receipt["native_component_digest"]
            == identity["native_component_digest"],
            "native result binds a different invocation",
        )
        work = adapter.work_units(self.artifacts.descriptor["shape"])
        require(
            receipt["original_cost"]["work_units"] == work,
            "native work receipt differs",
        )
        return ToolReply(
            dict(
                schema="hepta.cell.native-memory-result.v1",
                **observation,
                serving_admission=False,
                cost_scope="native child cost is separate; outer CellOwner measures full invoke",
            ),
            work,
            elapsed,
        )

    def invoke(self, invocation):
        self._validate(invocation)
        self.artifacts.verify_files()
        if not self.store.exists():
            self.store.parent.mkdir(parents=True, exist_ok=True)
            paths = self.artifacts.paths
            adapter.initialize(
                self.store,
                paths["driver"],
                paths["model.bin"],
                paths["manifest.json"],
                paths["build-evidence.json"],
                self.partition.digest,
                self.epoch,
                self.caller_component_digest,
            )
        identity = self._identity()
        return self._reply(
            adapter.execute(self.store, self._request(invocation, identity)),
            invocation,
            identity,
        )

    def readback(self, invocation):
        self._validate(invocation)
        self.artifacts.verify_files()
        if not (self.store / "identity.json").is_file():
            return None
        identity = self._identity()
        observation = adapter.readback(self.store, invocation.operation_id)
        if observation["state"] != "completed":
            return None
        with closing(
            sqlite3.connect(self.owner_database.as_uri() + "?mode=ro", uri=True)
        ) as db:
            rows = db.execute(
                "SELECT elapsed_ns FROM attempts WHERE partition=? AND request=? AND phase='invocation' ORDER BY rowid",
                (self.partition.digest, invocation.request_id),
            ).fetchall()
        if len(rows) != 1 or type(rows[0][0]) is not int or not 0 < rows[0][0] < 2**63:
            return None
        return self._reply(observation, invocation, identity, rows[0][0])


def native_memory_cell(
    artifacts, native_root, owner_database, partition, *, epoch=0, budget=Budget()
):
    """Freeze artifacts first, construct ToolCell, then bind its real caller ID."""
    port = NativeMemoryPort(
        artifacts, native_root, owner_database, partition, epoch, budget
    )
    bundle = digest(["hepta.native-memory-tool-bundle.v1", artifacts.descriptor])
    cell = ToolCell(TOOL_NAME, port.tool_digest, port, bundle)
    port.bind(cell.identity.digest)
    return cell

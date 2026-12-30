"""Identity wrapping is explicit. It never reserves or authorizes an action."""
from dataclasses import asdict, dataclass, replace
import hashlib
from pathlib import Path
from durable_state_v1.budget_types import Binding
from .retained_contract import (PROFILE, WIRE, MEMBERS, FULL_LIMITS, MAX_RETAINED,
    MAX_OWNER_OPERATIONS, Unsupported, canonical, digest, hex_digest)

EXECUTABLES = ("retained_contract.py", "typed_wire.py", "bounded_codec.py",
               "storage_bindings.py", "scope_readback.py", "storage_bounds.py",
               "storage_joint_bridge.py", "producer_guard.py", "method_origin.py")

def source_generation():
    root = Path(__file__).resolve().parent
    rows = [{"path": name, "sha256": hashlib.sha256((root / name).read_bytes()).hexdigest()}
            for name in EXECUTABLES]
    return digest({"schema": "hepta.copy15-storage-source.v1", "files": rows})

def resource_record(original_resource_digest):
    hex_digest(original_resource_digest, "original exact resource profile")
    return {"schema": "hepta.copy15-retained-resource.v1",
        "base_resource_profile_digest": original_resource_digest, "storage_profile": PROFILE,
        "wire": WIRE, "source_generation": source_generation(), "limits": list(FULL_LIMITS),
        "maximum_operations": MAX_OWNER_OPERATIONS, "maximum_retained_bytes": MAX_RETAINED,
        "scope": "one paid decision before generation; same frozen four members"}

def wrap_binding(original):
    if type(original) is not Binding:
        raise Unsupported("original nominal Binding")
    return replace(original, resource_profile_digest=digest(resource_record(
        original.resource_profile_digest)))

@dataclass(frozen=True)
class BindingScope:
    """Retains original identities and their deterministic new storage wrapping."""
    original: tuple

    def __post_init__(self):
        if (type(self.original) is not tuple or len(self.original) != 4
                or tuple(k for k, _ in self.original) != MEMBERS
                or any(type(b) is not Binding for _, b in self.original)
                or len({b.objective_digest for _, b in self.original}) != 1):
            raise Unsupported("all four original frozen task bindings in fixed order")

    def bound(self):
        return {key: wrap_binding(value) for key, value in self.original}

    def as_record(self):
        return {"original": {k: asdict(v) for k, v in self.original},
                "bound": {k: asdict(v) for k, v in self.bound().items()},
                "source_generation": source_generation(), "authority": "DENY_ALL"}

    def identity(self):
        return hashlib.sha256(canonical(self.as_record())).hexdigest()

"""Explicit consumer epoch; historical producer runtime remains artifact data."""

from .stage_identity import FILES as PRODUCER_FILES, ROOT, identity as producer_identity
from .child_identity import STDLIB
from .common import fields, nonce, sha


SCHEMA = "hepta.public-stage-memory-consumer-identity.v1"
FILES = PRODUCER_FILES + ("stage_planner.py", "stage_planner_identity.py", "stage_planner_child.py")
PROFILE = "hepta.full-v3-memory-current-prefix-decision.v1"


def identity():
    value = producer_identity()
    for name in FILES[len(PRODUCER_FILES):]:
        path = ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError("public consumer source link or escape")
        value["project_module_sha256"][name] = sha(path.read_bytes())
    value.update(schema=SCHEMA, consumer_profile=PROFILE,
        scope="full prior v3 restore and conditional current prefix decision; no owner custody or dispatch authority")
    return value


def check_producer(value, consumer):
    """Recognize frozen producer code, without rewriting or reissuing its identity."""
    fields(value, ("schema", "project_module_sha256", "runtime", "scope", "derivation_profile"))
    if (value["schema"] != "hepta.public-stage-window-child-identity.v1"
            or value["derivation_profile"] != consumer["derivation_profile"]
            or value["scope"] != "declared public probe/stage derivation only; external owner must bind historical windows and current rights"
            or value["project_module_sha256"] != {name: consumer["project_module_sha256"][name] for name in PRODUCER_FILES}):
        raise ValueError("complete artifact must retain the recognized frozen producer code identity")
    runtime = value["runtime"]
    fields(runtime, ("implementation", "python_version", "executable_sha256", "unicode_version", "byteorder", "optimize", "declared_stdlib_modules"))
    if (runtime["implementation"] != "CPython" or runtime["byteorder"] not in ("little", "big")
            or type(runtime["optimize"]) is not int or runtime["optimize"] not in (0, 1, 2)):
        raise ValueError("declared original CPython integer semantics required")
    nonce(runtime["executable_sha256"])
    for key in ("python_version", "unicode_version"):
        if type(runtime[key]) is not str or not 1 <= len(runtime[key]) <= 4096:
            raise ValueError("bounded original runtime description required")
    fields(runtime["declared_stdlib_modules"], STDLIB)
    for module in runtime["declared_stdlib_modules"].values():
        if type(module) is not dict:
            raise ValueError("complete original runtime module description required")
        if module.get("kind") == "file":
            fields(module, ("kind", "sha256"))
            nonce(module["sha256"])
        else:
            fields(module, ("kind",))
            if module["kind"] not in ("built-in", "frozen"):
                raise ValueError("recognized original runtime module kind required")

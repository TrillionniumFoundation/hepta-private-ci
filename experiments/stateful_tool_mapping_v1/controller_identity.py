"""One separate public controller epoch; the ten producer files stay unchanged."""
from pathlib import Path
from experiments.stateful_tool_loop_v2.common import sha
from experiments.stateful_tool_loop_v2.stage_identity import FILES as OLD_FILES, identity as old_identity

ROOT = Path(__file__).resolve().parents[2]
FILES = tuple("experiments/stateful_tool_loop_v2/"+name for name in OLD_FILES) + tuple(
    "experiments/stateful_tool_mapping_v1/"+name for name in
    ("__init__.py", "protocol.py", "controller_identity.py", "controller_child.py"))
SCHEMA = "hepta.fixed-mapping-public-controller-identity.v1"


def identity():
    pins = {}
    for name in FILES:
        path = ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError("public controller source link or escape")
        pins[name] = sha(path.read_bytes())
    return dict(schema=SCHEMA, complete_public_sources=pins, producer=old_identity(),
                scope="fixed three probes and complete continued-data validation; no owner or current authority")

"""A new public derivation epoch extending the unchanged seven-file closure."""

from .child_identity import FILES as LEGACY_FILES, ROOT, identity as legacy_identity
from .common import sha
from .stage_belief import RULE


SCHEMA = "hepta.public-stage-window-child-identity.v1"
FILES = LEGACY_FILES + ("stage_belief.py", "stage_identity.py", "stage_child.py")


def identity():
    value = legacy_identity()
    for name in FILES[len(LEGACY_FILES):]:
        path = ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError("public source link or escape")
        value["project_module_sha256"][name] = sha(path.read_bytes())
    value.update(schema=SCHEMA, derivation_profile=RULE,
        scope="declared public probe/stage derivation only; external owner must bind historical windows and current rights")
    return value

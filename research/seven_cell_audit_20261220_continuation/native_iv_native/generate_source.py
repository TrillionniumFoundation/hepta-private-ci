"""Generate HIA instructions; never calculate IV moments or estimates on host."""

import argparse
import hashlib
from pathlib import Path
from types import ModuleType

MODULE = "temporal_iv_w_q8"
G_SHA = "1cab72dd0314e202b3c242a1d53ece9263fe5247e5073494154a3bee0aa1c189"


def load_bytes(path, name, expected=None, raw=None):
    path = Path(path).resolve()
    raw = path.read_bytes() if raw is None else raw
    if expected is not None and hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("source identity differs: " + str(path))
    module = ModuleType(name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)  # noqa: S102 -- emitter source only
    return module


def emitter_path():
    return (
        Path(__file__).resolve().parents[2]
        / "seven_cell_audit_20261219/hia_diagonal_state/generate_source.py"
    )


def render(emitter=None, content=None):
    here = Path(__file__).resolve().parent
    function = load_bytes(
        emitter or emitter_path(), "iv_pinned_emitter", G_SHA
    ).Function

    def local(filename, name):
        raw = None if content is None else content[filename]
        return load_bytes(here / filename, name, raw=raw)

    op = local("emitter_ops.py", "iv_emitter_ops")
    entry = local("iv_entry.py", "iv_entry")
    small = local("small_limbs.py", "iv_small_limbs")
    products = local("wide_products.py", "iv_wide_products")
    bodies = [
        entry.entry(function, op),
        *op.functions(function),
        *small.functions(function, op),
        *products.functions(function, op),
    ]
    return f"hia-asm.v1 hepta.hia.program.v9 {MODULE}\n" + "\n".join(bodies) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emitter", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8") as handle:
        handle.write(render(args.emitter))


if __name__ == "__main__":
    main()

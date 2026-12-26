"""Compile unmodified Hepta source in a private leaf build, outside the monorepo workspace."""

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build(directory):
    out = directory.resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    src = Path(__file__).resolve().parent
    rs = src.parents[4] / "codex-rs"
    neuron = rs / "hepta-neuron" / "src" / "hcsn_qvi.rs"
    feedback = rs / "hepta-ndu" / "src" / "feedback_generation.rs"
    if (
        digest(neuron)
        != "dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28"
        or digest(feedback)
        != "520f53dcbf8abf015602f0eaeb2835b5a300787b815716e33ba340e8c4fa5e47"
    ):
        raise ValueError("use the frozen upstream")
    types = rs / "hepta-types" / "src"
    leaf = out / "build"
    leaf.mkdir()
    (leaf / "Cargo.toml").write_text(
        '[package]\nname="codex-hepta-types"\nedition="2024"\nversion="0.0.0"\n'
        '[lib]\nname="codex_hepta_types"\npath='
        + json.dumps((types / "lib.rs").as_posix(), ensure_ascii=False)
        + "\n"
        '[dependencies]\nsha2="=0.10.9"\n'
    )
    shutil.copyfile(src / "types.lock", leaf / "Cargo.lock")
    subprocess.run(
        ["cargo", "build", "--release", "--locked", "--target-dir", leaf / "target"],
        cwd=leaf,
        check=True,
    )
    lib = leaf / "target" / "release"
    common = [
        "rustc",
        "--edition=2024",
        "-O",
        "-L",
        f"dependency={lib}/deps",
        "--extern",
        f"codex_hepta_types={lib}/libcodex_hepta_types.rlib",
    ]
    deps = []
    for name, path in (("hcsn_qvi", neuron), ("hepta_feedback", feedback)):
        target = out / f"lib{name}.rlib"
        subprocess.run(
            [*common, "--crate-type=rlib", "--crate-name=" + name, path, "-o", target],
            check=True,
        )
        deps.extend(["--extern", f"{name}={target}"])
    binary = out / "session-owner"
    subprocess.run(
        [*common, *deps, "--cfg", "shared_portfolio", "forward.rs", "-o", binary],
        cwd=src.parent,
        check=True,
    )
    files = [
        neuron,
        feedback,
        src / "types.lock",
        src / "session.rs",
        src.parent / "forward.rs",
        *sorted(types.rglob("*.rs")),
    ]
    with (out / "inputs.json").open("x") as f:
        print(
            json.dumps(
                {
                    "binary": digest(binary),
                    "rustc": subprocess.check_output(
                        ["rustc", "--version"], text=True
                    ).strip(),
                    "sources": {
                        str(p.relative_to(rs.parent)): digest(p) for p in files
                    },
                },
                indent=2,
            ),
            file=f,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    build(p.parse_args().directory)

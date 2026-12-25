"""Build only the two numeric probe libraries; never runs qualification."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess

COMPILER_SHA = "b1c851a0896fa6071f800e1146c3c27d0c6cf85059e9a6281b46d42908a3f59f"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(args):
    root = Path(__file__).resolve().parent
    assert sha(args.compiler) == COMPILER_SHA, "unqualified HIA compiler"
    args.output.mkdir(parents=True, exist_ok=False)
    commands = []

    def execute(command, input_bytes=None, object_path=None):
        result = subprocess.run(command, input=input_bytes, capture_output=True, check=False)
        index = len(commands)
        (args.output / f"command-{index}.stderr").write_bytes(result.stderr)
        if object_path is None:
            (args.output / f"command-{index}.stdout").write_bytes(result.stdout)
        else:
            object_path.write_bytes(result.stdout)
        commands.append({"argv": [str(v) for v in command], "exit_code": result.returncode,
                         "stdout_sha256": hashlib.sha256(result.stdout).hexdigest(),
                         "stderr_sha256": hashlib.sha256(result.stderr).hexdigest()})
        if result.returncode:
            raise RuntimeError(f"build command {index} failed: {result.stderr.decode(errors='replace')}")
        return result.stdout

    obj, hia, rust = (args.output / name for name in ("cell_head.o", "cell_head.so", "reference.so"))
    execute([str(args.compiler)], (root / "cell_head.hepta").read_bytes(), obj)
    execute(["ld", "-shared", "-z", "noexecstack", "-Bsymbolic", "-o", str(hia), str(obj)])
    execute([str(args.rustc), "--edition=2021", "--crate-type=cdylib", "-C", "opt-level=3",
             "-C", "panic=abort", str(root / "reference.rs"), "-o", str(rust)])
    version = execute([str(args.rustc), "--version", "--verbose"]).decode()
    linker = execute(["ld", "--version"]).decode()
    receipt = {"commands": commands, "hia_compiler_sha256": sha(args.compiler),
               "rustc_sha256": sha(args.rustc), "rustc_version": version,
               "linker_version": linker, "platform": platform.platform(),
               "inputs": {name: sha(root / name) for name in ("cell_head.hepta", "reference.rs")},
               "outputs": {p.name: {"bytes": p.stat().st_size, "sha256": sha(p)} for p in (obj, hia, rust)},
               "execution": "build only; no native head evaluation"}
    (args.output / "BUILD.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps(receipt, indent=2, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("compiler", "rustc", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    main(parser.parse_args())

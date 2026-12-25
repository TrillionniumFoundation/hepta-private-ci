"""Rebuild in a fresh directory and compare numerical results, including cold service."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def main(compiler, dataset):
    if sha256(dataset.read_bytes()).hexdigest() != "e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd":
        raise ValueError("expected unmodified optdigits.tra")
    with tempfile.TemporaryDirectory(prefix="seven-") as tmp:
        folder = Path(tmp) / "native"
        credit = folder / "credit.so"
        roles = ["--dataset", dataset, "--libs", folder]
        checks = [
            ("build_hia", [compiler, folder], "hia_build"),
            ("check_step", [credit], "step_result"),
            ("check_roles", [folder], "role_checks"),
            ("pilot", [folder], "pilot"),
            ("price_diagnostic", [folder], "price_diagnostic"),
            ("views", ["--local-check", credit], "views_cpu"),
            ("check_outcomes", [credit], "outcomes"),
            ("writers", [dataset, folder], "writers"),
            ("split", [dataset, folder / "split.so"], "split"),
            ("improver", [credit], "improver"),
            ("shift", [folder], "shift"),
            ("mix", [credit], "mix"),
            ("live_roles", roles, "live_roles"),
            ("serve", roles, "serve"),
        ]
        for script, args, reference in checks:
            path = HERE / (reference + ".json")
            if path.is_file():
                expected = json.loads(path.read_bytes())
            else:
                with gzip.open(str(path) + ".gz") as stream:
                    expected = json.load(stream)
            command = [sys.executable, "-B", HERE / (script + ".py"), *args]
            actual = json.loads(subprocess.check_output(command, cwd=tmp))
            if actual != expected:
                raise ValueError(f"numeric or provenance discrepancy in {script}")
            print(f"ok {script}", flush=True)
        print(f"{len(checks)} exact JSON comparisons, including both archived capture sets")


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("compiler", type=Path)
    args.add_argument("dataset", type=Path)
    cli = args.parse_args()
    main(cli.compiler.resolve(strict=True), cli.dataset.resolve(strict=True))

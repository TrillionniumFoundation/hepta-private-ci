"""Explicit real-as/objcopy differential for the fixed packing component.

Run only after review, with exact input/tool identities. The packed producer is
never executed. This qualifies the cumulative packing transport, not a build.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys

HIA = Path(__file__).resolve().parents[1]
IMAGE_SHA = "6ff6f9521f897b916abf639d432e6d12af6e6577f1fb9beff1f5dd0c2ee9786a"
ORACLE_SHA = "4a53017684bcc1584dd0f069c55222fdf7a827df813e06ac5cc242864d2b8342"
ASSEMBLY_SHA = "ab2a4eadc8869587d17fe7cc2b9fb5b75f98a5cd021a8f61d565ba3bfc974d97"


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw_spec = args.spec.read_bytes()
    spec = json.loads(raw_spec)
    require(set(spec) == {"schema", "packing_image", "producer", "tools"}
            and spec["schema"] == "codex.hia.producer-entry-packing-differential-spec.v1",
            "closed differential spec differs")
    require(spec["packing_image"]["sha256"] == IMAGE_SHA, "only the qualified packing image is accepted")
    captured = {args.spec.resolve(): raw_spec}
    values = {}
    for key in ("packing_image", "producer"):
        item = spec[key]
        require(set(item) == {"path", "sha256"} and Path(item["path"]).is_absolute(),
                "absolute exact input selection required")
        path = Path(item["path"]).resolve(strict=True)
        raw = path.read_bytes()
        require(sha(raw) == item["sha256"], "selected input digest differs")
        captured[path] = values[key] = raw
    require(set(spec["tools"]) == {"as", "objcopy"}, "exact real tool inventory required")
    tools = {}
    for name, row in spec["tools"].items():
        require(set(row) == {"path", "sha256"} and Path(row["path"]).is_absolute(),
                "absolute pinned tool required")
        found = shutil.which(name)
        require(found is not None, "required installed tool is absent: " + name)
        path = Path(found).resolve(strict=True)
        require(path == Path(row["path"]).resolve(strict=True)
                and sha(path.read_bytes()) == row["sha256"], "installed tool identity differs")
        tools[name] = {"path": str(path), "sha256": row["sha256"]}
    oracle_path = HIA / "tests/baselines/native_producer_budget_818.py"
    baseline_assembly = oracle_path.with_suffix(".S")
    require(sha(oracle_path.read_bytes()) == ORACLE_SHA
            and sha(baseline_assembly.read_bytes()) == ASSEMBLY_SHA, "original oracle identity differs")
    require(sha((HIA / "native_producer_budget.S").read_bytes()) == ASSEMBLY_SHA,
            "current fixed assembly differs from original")
    for path in (oracle_path, baseline_assembly, HIA / "native_producer_budget.py",
                 HIA / "native_producer_budget.S",
                 HIA / "experimental/native_producer_entry_packing/child.py",
                 HIA / "experimental/native_producer_entry_packing/execute.py"):
        captured[path] = path.read_bytes()
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    legacy, candidate = output / "legacy", output / "candidate"
    legacy.mkdir()
    candidate.mkdir()
    image_path = output / "packing.image.bin"
    image_path.write_bytes(values["packing_image"])
    original = load("packing_original_differential", oracle_path)
    current = load("packing_current_differential", HIA / "native_producer_budget.py")
    driver = load("packing_cumulative_differential",
                  HIA / "experimental/native_producer_entry_packing/execute.py")
    report = {"schema": "codex.hia.producer-entry-packing-differential.v1", "passed": False,
              "assembly_mocked": False, "text_builder_mocked": False,
              "wrapped_producer_executed": False, "fresh_bootstrap_executed": False,
              "production_integration": False, "spec_sha256": sha(raw_spec), "tools": tools,
              "python": sys.version, "python_executable": sys.executable,
              "producer_sha256": sha(values["producer"]), "packing_image_sha256": IMAGE_SHA,
              "oracle_sha256": ORACLE_SHA, "assembly_sha256": ASSEMBLY_SHA}
    try:
        expected, old_commands = original.wrap(values["producer"], legacy)
        (legacy / "output.elf").write_bytes(expected)

        class Packer:
            def pack(self, image, stub, unused_directory):
                self.receipt, product = driver.invoke(image_path, IMAGE_SHA, image, stub,
                                                       candidate / "packing-call")
                return product

        packer = Packer()
        actual, new_commands = current.wrap(values["producer"], candidate, entry_packer=packer)
        (candidate / "output.elf").write_bytes(actual)
        require(actual == expected, "complete original/new wrapper bytes differ")
        require((legacy / "budget.bin").read_bytes() == (candidate / "budget.bin").read_bytes(),
                "real original/new launcher bytes differ")
        require(all(path.read_bytes() == raw for path, raw in captured.items()),
                "differential sources changed")
        require(all(sha(Path(row["path"]).read_bytes()) == row["sha256"] for row in tools.values()),
                "installed tools changed")
        report.update(passed=True, output_bytes=len(actual), output_sha256=sha(actual),
                      complete_bytes_equal=True, original_commands=old_commands,
                      candidate_commands=new_commands, packing_driver=packer.receipt,
                      stub_sha256=sha((candidate / "budget.bin").read_bytes()),
                      stub_bytes=(candidate / "budget.bin").stat().st_size, inputs_unchanged=True)
    except BaseException as error:
        report["error"] = type(error).__name__ + ": " + str(error)
        raise
    finally:
        report["inputs"] = {str(path): {"bytes": len(raw), "sha256": sha(raw)}
                            for path, raw in captured.items()}
        (output / "differential-report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": report["passed"], "output_bytes": report["output_bytes"],
                      "output_sha256": report["output_sha256"], "report": str(output / "differential-report.json")}))


if __name__ == "__main__":
    main()

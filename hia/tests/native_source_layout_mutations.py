"""Coherently rehash rejected source-layout evidence in isolated fixtures."""
import hashlib
import json
from pathlib import Path
import struct

from native_source_layout_backend import MODE

CASES = ("budget-wall", "unsupported-complete-claim", "batch-not-equal", "wrong-prepared-source",
         "observer-abi-status", "observer-source-changed", "observer-budget", "producer-schema-downgrade",
         "wrong-layout-offset", "wrong-metadata-count", "request-capacity")


def selected(build):
    return build.get("source_package_framing") == MODE


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def render(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def mutate(native, case):
    selected = native / "native-source-layout"
    paths = {"build": native / "build.json", "producer": native / "native-producer/producer-receipt.json",
             "backend": selected / "backend.json", "kernel": selected / "kernel.json",
             "batch": selected / "batch.json", "compilation": selected / "batch-compilation.json",
             "recipe": selected / "package.json", "invocation": selected / "calls/package.receipt.json"}
    docs = {key: json.loads(path.read_bytes()) for key, path in paths.items()}
    if case == "budget-wall":
        docs["backend"]["budget_wall_seconds"] = 21
    elif case == "unsupported-complete-claim":
        docs["backend"]["whole_native_delivery_qualified"] = True
    elif case == "batch-not-equal":
        docs["batch"]["bootstrap_object_equal"] = False
    elif case == "wrong-prepared-source":
        docs["kernel"]["prepared_source_sha256"] = "0" * 64
    elif case == "observer-abi-status":
        docs["invocation"]["abi_status"] = 1
    elif case == "observer-source-changed":
        docs["invocation"]["source_unchanged"] = False
    elif case == "observer-budget":
        docs["invocation"]["limits"]["cpu_seconds"] = 11
    elif case == "producer-schema-downgrade":
        docs["producer"]["schema"] = "codex.hia.native-source-producer.v5"
    elif case == "wrong-layout-offset":
        layout = bytearray((selected / "layout.bin").read_bytes())
        struct.pack_into("<Q", layout, 32, 25)
        for path in (selected / "layout.bin", selected / "calls/package.output.bin"):
            path.write_bytes(layout)
        docs["recipe"]["layout_sha256"] = sha(layout)
        docs["invocation"]["output_sha256"] = sha(layout)
    elif case == "wrong-metadata-count":
        metadata = bytearray((selected / "calls/package.input.bin").read_bytes())
        struct.pack_into("<Q", metadata, 8, 1)
        (selected / "calls/package.input.bin").write_bytes(metadata)
        docs["recipe"]["metadata_sha256"] = sha(metadata)
        docs["invocation"]["input_sha256"] = docs["invocation"]["source_sha256"] = sha(metadata)
        path = selected / "calls/package.request.json"
        request = json.loads(path.read_bytes())
        request["source_sha256"] = sha(metadata)
        path.write_text(json.dumps(request, sort_keys=True) + "\n")
        docs["recipe"]["request_sha256"] = sha(path.read_bytes())
    elif case == "request-capacity":
        path = selected / "calls/package.request.json"
        request = json.loads(path.read_bytes())
        request["capacity"] += 1
        path.write_text(json.dumps(request, sort_keys=True) + "\n")
        docs["recipe"]["request_sha256"] = sha(path.read_bytes())
    else:
        raise AssertionError("unknown exact control")

    def publish(key):
        raw = render(docs[key]); paths[key].write_bytes(raw); return sha(raw)

    docs["recipe"]["invocation_sha256"] = publish("invocation")
    kernel_hash = publish("kernel")
    docs["backend"]["kernel_receipt_sha256"] = kernel_hash
    docs["recipe"]["kernel_receipt_sha256"] = kernel_hash
    docs["producer"]["source_layout_kernel_receipt_sha256"] = kernel_hash
    recipe_hash = publish("recipe")
    docs["backend"]["package_recipe_sha256"] = recipe_hash
    docs["producer"]["source_layout_recipe_sha256"] = recipe_hash
    docs["build"]["native_source_layout_recipe_sha256"] = recipe_hash
    producer_hash = publish("producer")
    docs["build"]["native_producer_receipt_sha256"] = producer_hash
    docs["batch"]["native_producer_receipt_sha256"] = producer_hash
    docs["compilation"]["producer_receipt_sha256"] = producer_hash
    docs["batch"]["compilation_sha256"] = publish("compilation")
    docs["backend"]["batch_receipt_sha256"] = publish("batch")
    docs["build"]["native_source_layout_receipt_sha256"] = publish("backend")
    publish("build")


def rejected_cases(directory, module, reject):
    directory = Path(directory)
    names = ["build.json", "native-producer/producer-receipt.json", module + ".link"]
    names += ["native-source-layout/" + name for name in (
        "backend.json", "kernel.json", "batch.json", "batch-compilation.json", "package.json", "layout.bin",
        "calls/package.receipt.json", "calls/package.request.json", "calls/package.input.bin", "calls/package.output.bin")]
    originals = {directory / name: (directory / name).read_bytes() for name in names}
    for case in CASES:
        try:
            mutate(directory, case)
            link = directory / (module + ".link")
            lines = link.read_text().splitlines()
            matches = [i for i, line in enumerate(lines) if line.startswith("build_report_sha256=")]
            if len(matches) != 1:
                raise AssertionError("one original Cargo build report binding is required")
            lines[matches[0]] = "build_report_sha256=" + sha((directory / "build.json").read_bytes())
            link.write_text("\n".join(lines) + "\n")
            reject("source-layout-" + case)
        finally:
            for path, raw in originals.items():
                path.write_bytes(raw)

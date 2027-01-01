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


def mutate(native, case, package_index=None):
    selected = native / "native-source-layout"
    producer = json.loads((native / "native-producer/producer-receipt.json").read_bytes())
    complete = producer.get("schema") == "codex.hia.native-source-producer-batches.v2"
    if complete:
        if type(package_index) is not int or not 0 <= package_index < producer["batch_count"]:
            raise AssertionError("one actual native layout package is required")
        package = selected / "packages" / f"{package_index:06d}"
    else:
        if package_index is not None:
            raise AssertionError("single package mutation has no batch index")
        package = selected
    paths = {"build": native / "build.json", "producer": native / "native-producer/producer-receipt.json",
             "backend": selected / "backend.json", "kernel": selected / "kernel.json",
             "batch": selected / "batch.json", "compilation": selected / "batch-compilation.json",
             "recipe": package / "package.json", "invocation": package / "calls/package.receipt.json"}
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
        layout = bytearray((package / "layout.bin").read_bytes())
        struct.pack_into("<Q", layout, 32, 25)
        for path in (package / "layout.bin", package / "calls/package.output.bin"):
            path.write_bytes(layout)
        docs["recipe"]["layout_sha256"] = sha(layout)
        docs["invocation"]["output_sha256"] = sha(layout)
    elif case == "wrong-metadata-count":
        metadata = bytearray((package / "calls/package.input.bin").read_bytes())
        struct.pack_into("<Q", metadata, 8, 1)
        (package / "calls/package.input.bin").write_bytes(metadata)
        docs["recipe"]["metadata_sha256"] = sha(metadata)
        docs["invocation"]["input_sha256"] = docs["invocation"]["source_sha256"] = sha(metadata)
        path = package / "calls/package.request.json"
        request = json.loads(path.read_bytes())
        request["source_sha256"] = sha(metadata)
        path.write_text(json.dumps(request, sort_keys=True) + "\n")
        docs["recipe"]["request_sha256"] = sha(path.read_bytes())
    elif case == "request-capacity":
        path = package / "calls/package.request.json"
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
    if complete:
        from native_source_batches import batch_directory, batch_key
        aggregate_path = selected / "package.json"
        aggregate = json.loads(aggregate_path.read_bytes())
        aggregate["kernel_receipt_sha256"] = kernel_hash
        for index in range(producer["batch_count"]):
            path = selected / "packages" / f"{index:06d}" / "package.json"
            recipe = docs["recipe"] if index == package_index else json.loads(path.read_bytes())
            recipe["kernel_receipt_sha256"] = kernel_hash
            raw = render(recipe)
            path.write_bytes(raw)
            digest = sha(raw)
            aggregate[f"package_{index:06d}_recipe_sha256"] = digest
            path = native / "native-producer" / batch_directory(index) / "producer-receipt.json"
            leaf = json.loads(path.read_bytes())
            leaf["source_layout_kernel_receipt_sha256"] = kernel_hash
            leaf["source_layout_recipe_sha256"] = digest
            raw = render(leaf)
            path.write_bytes(raw)
            docs["producer"][batch_key(index)] = sha(raw)
        raw = render(aggregate)
        aggregate_path.write_bytes(raw)
        recipe_hash = sha(raw)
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
    common = ("backend.json", "kernel.json", "batch.json", "batch-compilation.json", "package.json")
    package_files = ("package.json", "layout.bin", "calls/package.receipt.json", "calls/package.request.json",
                     "calls/package.input.bin", "calls/package.output.bin")
    names += ["native-source-layout/" + name for name in common]
    producer = json.loads((directory / "native-producer/producer-receipt.json").read_bytes())
    if producer.get("schema") == "codex.hia.native-source-producer-batches.v2":
        count = producer["batch_count"]
        indexes = range(count)
        names += [f"native-source-layout/packages/{index:06d}/" + name
                  for index in indexes for name in package_files]
        names += [f"native-producer/batches/{index:06d}/native-producer/producer-receipt.json" for index in indexes]
    else:
        indexes = [None]
        names += ["native-source-layout/" + name for name in package_files]
    originals = {directory / name: (directory / name).read_bytes() for name in names}
    for index in indexes:
        for case in CASES:
            try:
                mutate(directory, case, index)
                link = directory / (module + ".link")
                lines = link.read_text().splitlines()
                matches = [i for i, line in enumerate(lines) if line.startswith("build_report_sha256=")]
                if len(matches) != 1:
                    raise AssertionError("one original Cargo build report binding is required")
                lines[matches[0]] = "build_report_sha256=" + sha((directory / "build.json").read_bytes())
                link.write_text("\n".join(lines) + "\n")
                prefix = "" if index is None else f"batch-{index:06d}-"
                reject("source-layout-" + prefix + case)
            finally:
                for path, raw in originals.items():
                    path.write_bytes(raw)

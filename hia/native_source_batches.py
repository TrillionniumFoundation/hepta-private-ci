"""Closed bounded batches for the existing native source-package producer."""
import hashlib
import json
import os

SCHEMA = "codex.hia.native-source-producer.v5"
COMMON = {
    "config_sha256": "selection.json", "producer_sha256": "producer.elf",
    "producer_manifest_sha256": "manifest.json", "cold_report_sha256": "cold.json",
    "execution_image_sha256": "execution.elf",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def plan(sources, package):
    """Preflight the entire inventory before selecting any disposable batch."""
    if not sources:
        package(sources)
    batches, current, size, seen = [], {}, 24, set()
    for name, raw in sources.items():
        one = package({name: raw})
        if name in seen:
            raise ValueError("duplicate global native source name")
        seen.add(name)
        member_bytes = len(one) - 24
        if current and (len(current) == 128 or size + member_bytes > (64 << 20)):
            package(current)
            batches.append(current)
            current, size = {}, 24
        current[name] = raw
        size += member_bytes
    if len(seen) != len(sources):
        raise ValueError("global native source inventory length differs")
    if current:
        package(current)
        batches.append(current)
    return batches


def write_receipt(path, receipt):
    raw = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode()
    pending = path.with_name(path.name + ".pending")
    pending.write_bytes(raw)
    os.replace(pending, path)
    return sha(raw)


def execute(parts, sources, directory, template, run_batch, captured, unchanged, evidence, package):
    """Return all objects only after every original batch and binding succeeds."""
    if len(parts) < 2:
        raise ValueError("aggregate requires multiple original batches")
    inventory = {}
    for part in parts:
        package(part)
        if set(inventory).intersection(part):
            raise ValueError("duplicate module across native batches")
        inventory.update(part)
    if inventory != sources:
        raise ValueError("native batch plan differs from the complete global inventory")
    receipt_path = directory / "producer-receipt.json"
    receipt = {
        **template, "schema": SCHEMA, "status": "running",
        "batch_count": len(parts), "module_count": len(sources), "batches": {},
        "sources": {name: sha(raw) for name, raw in sources.items()}, "objects": {},
        "budget_scope": "per-batch",
        "host_owner": "Python deterministic bounded partition, selection, custody and receipts; final dispatch only after the complete batch set passes",
    }
    write_receipt(receipt_path, receipt)
    objects = {}
    try:
        for index, part in enumerate(parts):
            label = format(index, "04d")
            child = directory / "batches" / label
            child.mkdir(mode=0o700, parents=True, exist_ok=False)
            produced, digest = run_batch(part, child)
            raw = (child / "producer-receipt.json").read_bytes()
            leaf = json.loads(raw)
            if (sha(raw) != digest or leaf.get("status") != "built"
                    or leaf.get("schema") != template["schema"]
                    or set(produced) != set(part)
                    or leaf["sources"] != {name: sha(value) for name, value in part.items()}
                    or leaf["objects"] != {
                        name: {"sha256": sha(value), "bytes": len(value)}
                        for name, value in produced.items()}
                    or set(objects).intersection(produced)):
                raise ValueError("native batch did not return its exact distinct source/object set")
            for key in (*COMMON, "compiler_sha256", "producer_driver_sha256",
                        "producer_batches_driver_sha256", "producer_cargo_helper_sha256",
                        "producer_budget_driver_sha256", "producer_budget_source_sha256"):
                if leaf[key] != template[key]:
                    raise ValueError("native batch common identity differs: " + key)
            for key in ("startup_text_backend", "entry_packing_backend",
                        "launcher_text_recipe_sha256", "entry_packing_recipe_sha256"):
                if leaf.get(key) != template.get(key):
                    raise ValueError("native batch launcher identity differs: " + key)
            for filename in (*evidence.values(), "producer-receipt.json"):
                path = child / filename
                captured[path] = path.read_bytes()
            objects.update(produced)
            receipt["batches"][label] = {"receipt_sha256": digest}
        if set(objects) != set(sources):
            raise ValueError("native aggregate omitted a global source/object")
        unchanged()
        receipt.update(status="built", inputs_unchanged=True, objects={
            name: {"sha256": sha(raw), "bytes": len(raw)} for name, raw in objects.items()})
    except BaseException as error:
        receipt.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        digest = write_receipt(receipt_path, receipt)
    return objects, digest

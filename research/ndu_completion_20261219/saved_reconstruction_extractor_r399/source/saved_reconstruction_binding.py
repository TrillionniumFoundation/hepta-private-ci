"""Actual source/result/registry and saved evaluation identity joins."""
from decimal import Decimal
from pathlib import Path
from saved_tensor_io import pin, parse_json, read_pinned

FREEZE_PIN = dict(bytes=14334,
    sha256="7e6240b4cd4f12211c86135d2780493c093088e3555564c2fce58b339143d396")
KINDS, SPLITS, PHASES = ("image", "speech"), ("validation", "test"), ("initial", "final")


def private_names():
    return tuple(f"{phase}.context_ndu.{kind}.{split}.pt"
                 for split in SPLITS for kind in KINDS for phase in ("HELDOUT_INPUT", "INITIAL", "FINAL"))


def public_names():
    return ("RESULT.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json", "SOURCE_FREEZE.json") + tuple(
        f"EVALUATION.context_ndu.{phase}.{split}.json" for phase in PHASES for split in SPLITS)


def manifest_check(manifest):
    if type(manifest) is not dict or set(manifest) != {"schema", "run_identity", "producer_identity", "files", "sources"}:
        raise ValueError("exact extraction manifest fields")
    if manifest["schema"] != "hepta.saved-reconstruction.execution-input.v1":
        raise ValueError("extraction manifest schema")
    for key in ("run_identity", "producer_identity"):
        value = manifest[key]
        if type(value) is not str or not 1 <= len(value) <= 128 or not value.isascii():
            raise ValueError("bounded declared execution identity")
    files = manifest["files"]
    if type(files) is not dict or set(files) != set(private_names() + public_names()):
        raise ValueError("twelve Tensor and eight public/source input identities")
    seen = set()
    for name, row in files.items():
        if type(row) is not dict or set(row) != {"path", "pin"}:
            raise ValueError("exact path and pin input")
        pin(row["pin"])
        path = row["path"]
        if (type(path) is not str or not Path(path).is_absolute() or len(path) > 4096
                or Path(path).name != name or path in seen):
            raise ValueError("distinct absolute original-name input paths")
        seen.add(path)
    if files["SOURCE_FREEZE.json"]["pin"] != FREEZE_PIN:
        raise ValueError("same reviewed producer source freeze")
    return files


def load_bindings(manifest, journal):
    if type(journal) is not dict or journal:
        raise ValueError("fresh binding journal")
    journal.update(status="STARTED", documents={}, current=None, tensor_before={})
    try:
        files = manifest_check(manifest)
        docs = {}
        for name in public_names():
            journal["current"] = name
            row = dict(read={})
            journal["documents"][name] = row
            raw = read_pinned(files[name]["path"], files[name]["pin"], row["read"])
            docs[name] = parse_json(raw)
            row["parsed"] = True
        result, freeze = docs["RESULT.json"], docs["SOURCE_FREEZE.json"]
        if (type(result) is not dict or result.get("schema") != "hepta.global-ndu-training-context-one-update.v1"
                or result.get("execution_complete") is not True
                or any(result.get(k) is not True for k in ("sources_unchanged", "inputs_unchanged", "rng_unchanged"))
                or result.get("status") not in ("PASSED_SINGLE_CONTEXT_UPDATE", "COMPLETED_WITHOUT_ACCEPTED_CONTEXT_UPDATE")):
            raise ValueError("completed same-source single context training record")
        expected_sources = {x["relative_path"]: {k: x[k] for k in ("bytes", "sha256")} for x in freeze["files"]}
        if (len(expected_sources) != len(freeze["files"]) or docs["SOURCE_BEFORE.json"] != expected_sources
                or docs["SOURCE_AFTER.json"] != expected_sources):
            raise ValueError("actual source observations equal the reviewed freeze")
        arms = result.get("arms")
        if (type(arms) is not list or len(arms) != 1 or type(arms[0]) is not dict
                or arms[0].get("arm") != "context_ndu" or arms[0].get("completed") is not True
                or arms[0].get("status") != "COMPLETED" or arms[0].get("beta") != Decimal("0.1")):
            raise ValueError("completed context_ndu arm and original beta")
        evidence = result.get("evidence")
        if type(evidence) is not dict or evidence.get("retention_errors") != []:
            raise ValueError("original evidence retention completed")
        registry = evidence.get("private_files")
        expected_registry = set(private_names()) | {
            "CURRENT.context_ndu.pt", "GRADIENT_POINT.context_ndu.pt", "GRADIENT.context_ndu.pt"}
        if type(registry) is not dict or set(registry) != expected_registry:
            raise ValueError("complete original PRIVATE15 registry")
        for name, value in registry.items():
            pin(value)
            if name in files and value != files[name]["pin"]:
                raise ValueError("actual private registry identity")
        updates = arms[0].get("accepted_updates")
        if (type(updates) is not int or updates not in (0, 1)
                or result.get("passed") is not (updates == 1)):
            raise ValueError("preserved accepted or zero-update producer outcome")
        for phase in PHASES:
            for split in SPLITS:
                name = f"EVALUATION.context_ndu.{phase}.{split}.json"
                doc = docs[name]
                if (type(doc) is not dict or doc != arms[0][phase][split]
                        or doc.get("label") != f"context_ndu.{phase}.{split}"
                        or doc.get("phase") != phase or doc.get("split") != split
                        or doc.get("heldout_kind") != "development_heldout"
                        or doc.get("used_for_step_selection") is not False
                        or set(doc.get("private_predictions", {})) != set(KINDS)
                        or set(doc.get("private_inputs", {})) != set(KINDS)):
                    raise ValueError("same actual evaluation and heldout scope")
                for kind in KINDS:
                    output = f"{phase.upper()}.context_ndu.{kind}.{split}.pt"
                    target = f"HELDOUT_INPUT.context_ndu.{kind}.{split}.pt"
                    if doc["private_predictions"][kind] != dict(file=output, **registry[output]):
                        raise ValueError("evaluation output receipt")
                    if doc["private_inputs"][kind]["artifact"] != dict(file=target, **registry[target]):
                        raise ValueError("evaluation input receipt")
        for split in SPLITS:
            if docs[f"EVALUATION.context_ndu.initial.{split}.json"]["private_inputs"] != docs[
                    f"EVALUATION.context_ndu.final.{split}.json"]["private_inputs"]:
                raise ValueError("same input receipt through initial and final")
        # Whole-byte admission of test files does not expose them to the selector.
        for name in private_names():
            journal["current"] = name
            row = {}
            journal["tensor_before"][name] = row
            read_pinned(files[name]["path"], files[name]["pin"], row)
        journal.update(status="COMPLETE", current=None, private_registry=registry,
                       accepted_updates=arms[0].get("accepted_updates"),
                       producer_transport_status_independently_revalidated=False)
        return docs
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise


def join_pair(kind, split, inputs, old, new, documents, journal):
    if type(journal) is not dict or journal:
        raise ValueError("fresh logical input join")
    journal.update(status="STARTED", kind=kind, split=split, completed_bindings=[])
    try:
        initial = documents[f"EVALUATION.context_ndu.initial.{split}.json"]
        final = documents[f"EVALUATION.context_ndu.final.{split}.json"]
        if (inputs["generation"] != initial["generation"] or old["generation"] != initial["generation"]
                or new["generation"] != final["generation"]):
            raise ValueError("per-phase saved generation equality")
        bindings = initial["private_inputs"][kind]["bindings"]
        if (type(bindings) is not dict or set(bindings) != {"source", "target", "mask", "lengths", "rows"}
                or inputs["normalized_inputs"] != bindings or bindings["source"] != bindings["target"]
                or bindings["rows"] != list(range(64))):
            raise ValueError("same normalized source-clone target binding")
        for name in ("target", "mask", "lengths"):
            actual = None if inputs[name] is None else inputs[name].identity()
            journal["current_binding"] = dict(field=name, actual=actual, expected=bindings[name])
            if actual != bindings[name]:
                raise ValueError("original logical Tensor identity")
            journal["completed_bindings"].append(journal["current_binding"])
        if any(x["rows"] != bindings["rows"] for x in (inputs, old, new)):
            raise ValueError("same complete event row order")
        journal.update(status="COMPLETE", current_binding=None,
                       initial_generation=initial["generation"], final_generation=final["generation"])
        return True
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise

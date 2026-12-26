"""Synthetic byte/metadata qualification; no genuine private manifest or model."""
import json
from pathlib import Path
import shutil
import tempfile
from execution_binding import BINDINGS, NAMES, identity
from checkpoint_slice import admit, export
from cohort_seal import admit_training_seal, collect, training_seal
import runtime_entry


def run_checks():
    with tempfile.TemporaryDirectory(prefix="natural-memory-synthetic-io-") as temporary:
        root = Path(temporary)
        parent = root/"parent"
        parent.mkdir()
        records = {}

        def retain(name, raw):
            path = parent/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            records[name] = identity(raw)

        def encoded(value):
            return (json.dumps(value, indent=2, sort_keys=True)+"\n").encode()

        # These opaque synthetic words test transport only. They are never
        # passed to a model constructor or submitted as private runtime inputs.
        words = b"\0"*3309076
        parameters = {name: identity(words) for name in NAMES}
        admission = {**{name: "synthetic binding" for name in BINDINGS}, "phase": "prepare"}
        prepared = {"completed": True, "phase": "prepare", "candidate_order": list(NAMES),
            "candidate_parameters": parameters, "new_gradients": 2, "new_proposals": 6,
            "anchor_unchanged": True, "eval_access": 0, "actual_trees": 0,
            "bank_manifest_sha256": "synthetic bank only"}
        for name in ("anchor", *NAMES[2:]):
            retain(f"checkpoints/{name}.words", words)
            retain(f"checkpoints/{name}.json", encoded({"transport_fixture_only": True}))
        retain("ADMISSION.json", encoded(admission))
        retain("PREPARATION.json", encoded(prepared))
        retain("COMPLETE.json", encoded(prepared))
        gradient_raw = b"synthetic gradient original; never numerically interpreted\n"
        retain("gradients/original.words", gradient_raw)
        manifest_raw = encoded({"files": records})
        (parent/"FILE_MANIFEST.json").write_bytes(manifest_raw)
        manifest_sha = identity(manifest_raw)["sha256"]
        destination = root/"slice"
        exported = export(parent, manifest_sha, "legacy_anchor", destination)
        _, returned, descriptor = admit(destination, exported["descriptor"]["sha256"], "legacy_anchor", admission)
        if (returned != prepared or descriptor["candidate_parameters"] != identity(words)
                or (destination/"checkpoints/anchor.words").read_bytes() != words
                or exported["descriptor"]["bytes"] > 65536):
            raise AssertionError("Exact complete candidate and bounded predecessor metadata")
        rejects = []

        def rejected(name, operation):
            try:
                operation()
            except ValueError:
                rejects.append(name)
            else:
                raise AssertionError("Required refusal did not occur: " + name)

        rejected("wrong_slice_identity", lambda: admit(destination, "0"*64, "legacy_anchor", admission))
        rejected("wrong_candidate", lambda: admit(destination, exported["descriptor"]["sha256"], NAMES[2], admission))
        wrong = {**admission, "physical_signature": "different synthetic physics"}
        rejected("wrong_physical_identity", lambda: admit(destination, exported["descriptor"]["sha256"], "legacy_anchor", wrong))
        damaged = root/"damaged_slice"
        shutil.copytree(destination, damaged)
        (damaged/"checkpoints/anchor.words").write_bytes(b"truncated synthetic words")
        rejected("damaged_checkpoint", lambda: admit(damaged, exported["descriptor"]["sha256"], "legacy_anchor", admission))
        (parent/"gradients/original.words").unlink()
        rejected("unretained_full_parent", lambda: export(parent, manifest_sha, "legacy_anchor", root/"must_not_export"))
        (parent/"gradients/original.words").write_bytes(gradient_raw)
        rejected("incomplete_train_cohort", lambda: collect({name: {} for name in NAMES[:-1]}, "train"))

        # A SHA-correct but incomplete train seal must fail before even opaque
        # bank extraction. The spy performs no read and no media decoding.
        inputs = root/"synthetic_inputs"
        inputs.mkdir()
        metadata = {"checkpoint_relative_name": "checkpoints/anchor.words", "original_utf8_records": {
            name: (destination/name).read_bytes().decode("utf-8")
            for name in exported["files"] if not name.endswith(".words")}}
        blobs = {"metadata.json": encoded(metadata), "candidate.words": words, "time.json": b"{}\n",
            "seal.json": encoded({"schema": "natural-memory-eight-candidate-training-seal-v1",
                                 "completed": True, "candidate_order": list(NAMES[:-1])}),
            "unread_bank.bin": b"invalid bank fixture; must never be opened"}
        for name, raw in blobs.items():
            (inputs/name).write_bytes(raw)
        config = {"role": "candidate", "candidate": "legacy_anchor", "split": "eval",
            "preparation_slice_sha256": exported["descriptor"]["sha256"],
            "training_seal_sha256": identity(blobs["seal.json"])["sha256"],
            "inputs": {name: identity(raw) for name, raw in blobs.items()},
            "input_roles": {"slice_metadata": "metadata.json", "checkpoint": "candidate.words",
                            "time_admission": "time.json", "training_seal": "seal.json", "bank": "unread_bank.bin"}}
        calls, original = [], runtime_entry.install_bank

        def forbidden_bank(*args):
            calls.append(True)
            raise AssertionError("Eval bank extraction preceded the complete training seal")

        runtime_entry.install_bank = forbidden_bank
        try:
            rejected("eval_before_complete_seal", lambda: runtime_entry.input_view(config, inputs, root, admission))
        finally:
            runtime_entry.install_bank = original
        if calls:
            raise AssertionError("Incomplete-seal refusal accessed the eval bank")
        # The real collector uses sorted JSON keys. Re-admission must restore
        # NAMES before calling the unchanged order-sensitive science selector.
        # The equal best proposals also exercise its frozen candidate tie rule.
        panels = {name: {"pooled_ce_decimal": str(score), "modal_quality": [.5]*4,
            "nonempty_text_probability": 1., "valid_four_output_probability": 1.,
            "expected_fee": .1}
            for name, score in zip(NAMES, (.1, .2, .3, .3, .3, .25, .25, .25))}
        seal = training_seal({"split": "train", "preparation_manifest_sha256": manifest_sha,
            "all_candidate_parameters": parameters, "bank_manifest_sha256": prepared["bank_manifest_sha256"],
            "admission_bindings": admission, "panels": panels,
            "records": {name: {"synthetic_only": True} for name in NAMES}})
        if seal["decision"]["selected_name"] != "pooled_step_1_8":
            raise AssertionError("The complete synthetic tie used a different frozen candidate order")
        order_checks = []
        for label, order in (("sorted", tuple(sorted(NAMES))),
                             ("frozen", NAMES), ("reversed", tuple(reversed(NAMES)))):
            reordered = {**seal, "panels": {name: seal["panels"][name] for name in order}}
            raw = encoded(reordered) if label == "sorted" else json.dumps(reordered).encode()
            path = root/(label+"_seal.json")
            path.write_bytes(raw)
            returned = admit_training_seal(path, identity(raw)["sha256"], manifest_sha, prepared, admission)
            if returned != seal:
                raise AssertionError("Serialized dictionary order changed the frozen scientific decision")
            order_checks.append(label)
        for label, altered in (
                ("missing_candidate_panel", {**seal, "panels": {name: panels[name] for name in NAMES[:-1]}}),
                ("extra_candidate_panel", {**seal, "panels": {**panels, "undeclared": panels[NAMES[0]]}}),
                ("changed_frozen_decision", {**seal, "decision": {**seal["decision"], "selected_name": NAMES[0]}})):
            raw = encoded(altered)
            path = root/(label+".json")
            path.write_bytes(raw)
            rejected(label, lambda: admit_training_seal(path, identity(raw)["sha256"],
                                                       manifest_sha, prepared, admission))
        # Follow the public eval input path after the valid seal. The spy only
        # records the handoff; it neither extracts nor decodes a bank/model.
        good_raw = encoded(seal)
        (inputs/"seal.json").write_bytes(good_raw)
        good_config = {**config, "training_seal_sha256": identity(good_raw)["sha256"],
            "inputs": {**config["inputs"], "seal.json": identity(good_raw)}}
        valid_root = root/"valid_eval_entry"
        valid_root.mkdir()
        bank_handoffs = []

        def record_bank(raw, destination):
            bank_handoffs.append((raw, destination))
            return destination

        runtime_entry.install_bank = record_bank
        try:
            view = runtime_entry.input_view(good_config, inputs, valid_root, admission)
        finally:
            runtime_entry.install_bank = original
        if len(bank_handoffs) != 1 or view["training_seal_sha256"] != identity(good_raw)["sha256"]:
            raise AssertionError("A complete seal did not reach exactly one eval bank handoff")
        return {"passed": True, "synthetic_only": True, "checkpoint_bytes_preserved": len(words),
            "complete_parent_verified_before_slice_export": True, "refusals": rejects,
            "eval_bank_extraction_calls_before_refusal": 0,
            "complete_seal_dictionary_orders_admitted": order_checks,
            "frozen_tie_selection_preserved": True,
            "complete_seal_eval_bank_handoffs": len(bank_handoffs),
            "model_constructions": 0, "media_decodes": 0,
            "genuine_private_input_manifests_fabricated_or_submitted": 0}

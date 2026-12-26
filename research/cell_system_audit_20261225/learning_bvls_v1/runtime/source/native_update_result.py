"""Actual native update bytes -> method-step record; no supplied replacement theta."""
import pathlib
from bindings import require, pinned, decode, sha, put_json
from native_inputs import ActualBatch, parameters
from head_artifacts import checked_profile, validate_document

def record_native_step(directory, batch, parent_pin, prepared, returned, wire):
    require(type(batch) is ActualBatch, "actual original Reader batch")
    invocation = batch.facts["invocation"]
    method = invocation["arm"]
    require(method in ("hia_local", "last_row", "shuffled_credit"), "fixed native update arm")
    require(prepared["role"] == returned["role"] == "update"
            and returned["input"] == prepared["input"]
            and returned["provenance"] == prepared["provenance"]
            and returned["native_confirmed"] == 1, "sole original update input/return")
    raw, output = pinned(returned["input"],8192), pinned(returned["output"],8192)
    context_raw = pinned(returned["provenance"],65536)
    context = decode(context_raw)
    parent = validate_document(decode(pinned(parent_pin,65536)),
                               checked_profile(invocation["profile"]))
    current_numbers, parent_numbers = parameters(batch.full_head), parameters(parent)
    words = wire.words(raw)
    require(context["schema"] == "hepta.learn.har.a4-update-context.v2"
            and context["unit"] == invocation["unit_id"]
            and context["learning_generation"] == invocation["learning_generation"]
            and context["source_batch"] == batch.source_batch
            and context["a2_input"] == batch.input_pin
            and context["actual_current_head"] == batch.head_pin
            and context["fixed_generation_parent"] == parent_pin,
            "actual update method/source/current/fixed parent")
    require([wire.signed(x) for x in words[24:49]] == current_numbers[24:]
            and [wire.signed(x) for x in words[49:74]] == parent_numbers[24:]
            and words[12:16] == wire.digest_words(bytes.fromhex(sha(context_raw)))
            and words[16:20] == wire.digest_words(bytes.fromhex(sha(wire.pack(current_numbers))))
            and words[20:24] == wire.digest_words(bytes.fromhex(sha(wire.pack(parent_numbers)))),
            "full original update arrays, not an identity used as a parameter")
    original_return = decode(pinned(returned["return"],32768))
    require(original_return["native_confirmed"] == 1 and original_return["return_u32"] == 592
            and bytes.fromhex(original_return["source_after_hex"])[32:-32] == raw
            and bytes.fromhex(original_return["output_after_hex"])[32:-32] == output,
            "literal original actual return")
    values = wire.decode_update(raw, output)
    return put_json(pathlib.Path(directory)/"STEP_RESULT.json",{
        "schema":"hepta.learn.har.a4-method-step.v2","method":method,
        "status":"NUMERIC_STEP_ONLY","current_head":batch.head_pin,
        "generation_parent":parent_pin,"source_batch":batch.source_batch,
        "original_native":returned,"theta25_from_original_result":values["theta"],
        "gradient25_from_original_result":values["gradient"],
        "adoption_authority":False,
    },65536)

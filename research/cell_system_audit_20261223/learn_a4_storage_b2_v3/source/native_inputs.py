"""Scientific A2 originals -> unchanged fixed A1 ABI. No model/native call here."""
from dataclasses import dataclass
import pathlib
from bindings import Q, require, integer, pinned, pin, read, decode, sha, json_bytes, put, put_json
from head_artifacts import checked_profile, validate_document
from raw_projection import original_invocation
from curator_inputs import Window
from training_binding import TrainingBatch

@dataclass(frozen=True)
class ActualBatch:
    input_pin: dict
    facts: dict
    windows: tuple
    full_head: dict
    head_pin: dict
    source_batch: dict

def training_batch(input_pin, qualification_pin, batch, references, *, capacity_config):
    require(type(batch) is TrainingBatch, "generation/role/seed/order-bound actual batch")
    source_batch = batch.binding()
    windows = batch.windows
    require(type(windows) in (tuple, list) and len(windows) == 16
            and all(type(w) is Window and type(w.target) is int and w.target in (0, 1)
                    for w in windows), "sixteen actual curator training rows")
    facts = original_invocation(input_pin, qualification_pin, references["a2_retained_checker"],
                                capacity_config=capacity_config)
    inv = facts["invocation"]
    require(inv["mode"] == "train_batch" and inv["phase"] == "train"
            and inv["windows"] == [w.a2() for w in windows]
            and inv["unit_id"] == source_batch["unit"]
            and inv["learning_generation"] == source_batch["learning_generation"]
            and (inv["ordinal"] == batch.step if inv["arm"] != "two_sided"
                 else inv["ordinal"] in (2*batch.step, 2*batch.step+1)),
            "actual original batch, generation, schedule and source order")
    root = pathlib.Path(inv["output_directory"])
    head_pin = pin(root / "SELECTED_HEAD.bytes", 65536)
    document = validate_document(decode(pinned(head_pin, 65536)), checked_profile(inv["profile"]))
    require(len(facts["calls"]) == 16 and inv["learning_generation"] in (1, 2),
            "complete same-head original Reader batch")
    return ActualBatch(dict(input_pin), facts, tuple(windows), document, head_pin, source_batch)

def parameters(document):
    return document["query_q24"] + document["key_q24"] + document["value_q24"] \
        + document["local_q24"] + [document["bias_q24"]]

def coordinates(matrix):
    require(type(matrix) is list and len(matrix) == 192, "full original16x12 input")
    for number in matrix:
        integer(number, -349525, 349525, "original input domain")
    for row in range(16):
        require(sum(abs(x) for x in matrix[12*row:12*(row+1)]) <= Q//4, "original row L1")
    return matrix

def original_call(batch, index):
    require(type(batch) is ActualBatch, "actual complete A2 batch")
    integer(index, 0, 15, "batch position")
    inv, call = batch.facts["invocation"], batch.facts["calls"][index]
    window = batch.windows[index]
    require(call["window_id"] == window.original["id"] and call["head"] == batch.facts["head_identity"],
            "original actual call and head")
    entry = decode(read(pathlib.Path(inv["output_directory"]) / "RESULT.json"))["completed_rows"][index]
    require(decode(pinned(entry["original_record"])) == call and entry["index"] == index,
            "actual retained per-call bytes")
    return window, call, entry["original_record"]

def eligibility_input(directory, batch, index, wire):
    """Header array identities remain A1 ABI identities, not R1 semantic hashes."""
    window, call, call_pin = original_call(batch, index)
    inv = batch.facts["invocation"]
    values = coordinates(list(window.values))
    numbers = parameters(batch.full_head)
    require(sha(wire.pack(numbers)) == batch.facts["head_identity"]["numeric_49_i64_le_sha256"]
            and sha(wire.pack(values)) == window.a2()["numeric_le_sha256"],
            "actual numerical bytes; no identity substituted for weights")
    context = {
        "schema": "hepta.learn.har.a4-eligibility-context.v2",
        "unit": inv["unit_id"], "learning_generation": inv["learning_generation"],
        "a2_input": batch.input_pin, "source_batch": batch.source_batch, "actual_reader_result": call_pin,
        "actual_a2_result": batch.facts["raw_result"], "head_payload": batch.head_pin,
        "head_identity": batch.facts["head_identity"], "window": window.a2(),
        "coordinates": [{"x": 0, "y": 0, "time_micros": i*160000} for i in range(16)],
        "batch_position": index, "model_score_from_original": call["score_q24"],
        "no_label_in_eligibility_payload": True,
    }
    context_raw = json_bytes(context)
    raw = wire.bind_frame(wire.header(wire.ELIG_INPUT_MAGIC, 1,
        bytes.fromhex(sha(context_raw)), bytes.fromhex(sha(wire.pack(numbers))),
        bytes.fromhex(sha(wire.pack(values)))) + numbers + values)
    require(len(raw) == 2120, "original A1 eligibility input profile")
    directory = pathlib.Path(directory)
    return {"role": "eligibility", "input": put(directory / "INPUT.bin", raw, 8192),
            "provenance": put(directory / "INPUT_PROVENANCE.json", context_raw, 65536),
            "source_numeric_sha256": sha(wire.pack(values)),
            "head_numeric_sha256": sha(wire.pack(numbers)), "expected_return_u32": 1736,
            "output_bytes": 1736, "workspace_bytes": 0, "native_reserved": 1}

def checked_eligibility(prepared, native, batch, index, wire):
    window, call, call_pin = original_call(batch, index)
    context = decode(pinned(prepared["provenance"], 65536))
    require(context["a2_input"] == batch.input_pin and context["actual_reader_result"] == call_pin
            and context["head_payload"] == batch.head_pin and context["window"] == window.a2()
            and context["model_score_from_original"] == call["score_q24"], "same actual eligibility provenance")
    raw, output = pinned(prepared["input"], 8192), pinned(native["output"], 8192)
    require(native["input"] == prepared["input"] and native["native_confirmed"] == 1,
            "actual returned native input")
    decoded = wire.decode_eligibility(raw, output)
    require(len(decoded["phi"]) == 25 and decoded["phi"][24] == Q
            and all(type(x) is int and abs(x) <= 174762 for x in decoded["phi"][:24])
            and len(decoded["weights"]) == 136, "original eligibility domain")
    return {"window_id": window.original["id"], "source_id": prepared["source_numeric_sha256"],
            "current_head_id": prepared["head_numeric_sha256"], "native": native,
            "original_A2_call": call_pin, "target": window.target, "score_q24": call["score_q24"],
            "x_q24": list(window.values), "phi_q24": decoded["phi"],
            "weights": decoded["weights"], "query_rows": decoded["query_rows"], "key_rows": decoded["key_rows"]}

def returned_geometry(row, batch, index, wire):
    """Read the original output again; cached phi/W supplied by callers is not used."""
    window, call, call_pin = original_call(batch, index)
    native = row["native"]
    raw, output = pinned(native["input"], 8192), pinned(native["output"], 8192)
    context_raw = pinned(native["provenance"], 65536)
    context = decode(context_raw)
    numbers, values = parameters(batch.full_head), list(window.values)
    words = wire.words(raw)
    require(native["role"] == "eligibility" and native["native_confirmed"] == 1
            and [wire.signed(x) for x in words[24:73]] == numbers
            and [wire.signed(x) for x in words[73:]] == values
            and words[12:16] == wire.digest_words(bytes.fromhex(sha(context_raw)))
            and words[16:20] == wire.digest_words(bytes.fromhex(sha(wire.pack(numbers))))
            and words[20:24] == wire.digest_words(bytes.fromhex(sha(wire.pack(values)))),
            "actual native input numerical/head/source/context binding")
    require(context["a2_input"] == batch.input_pin and context["actual_reader_result"] == call_pin
            and context["head_payload"] == batch.head_pin and context["window"] == window.a2()
            and context["source_batch"] == batch.source_batch
            and context["batch_position"] == index and context["model_score_from_original"] == call["score_q24"]
            and row["source_id"] == window.a2()["numeric_le_sha256"]
            and row["current_head_id"] == batch.facts["head_identity"]["numeric_49_i64_le_sha256"]
            and row["score_q24"] == call["score_q24"] and row["target"] == window.target,
            "retained original provenance, no replacement residual or head")
    returned = decode(pinned(native["return"], 32768))
    require(returned["native_confirmed"] == 1 and returned["return_u32"] == 1736
            and bytes.fromhex(returned["source_after_hex"])[32:-32] == raw
            and bytes.fromhex(returned["output_after_hex"])[32:-32] == output,
            "output is the actual raw native return, not a caller phi")
    return wire.decode_eligibility(raw, output)

def credits(directory, arm, batch, rows, modules):
    """Only three frozen credit rules; original native W/phi stay retained."""
    require(arm in ("hia_local", "last_row", "shuffled_credit") and len(rows) == 16,
            "fixed HIA arms and batch")
    exact_learning = modules["exact_learning"]
    geometry = [returned_geometry(row, batch, i, modules["wire"]) for i, row in enumerate(rows)]
    values = [{"id": r["window_id"], "score_q24": r["score_q24"], "target": r["target"],
               "phi_q24": geometry[i]["phi"]} for i, r in enumerate(rows)]
    if arm == "shuffled_credit":
        transformed = exact_learning.shifted_credit(values)
    else:
        transformed = []
        for index, row in enumerate(rows):
            values_q24 = list(batch.windows[index].values)
            phi = geometry[index]["phi"] if arm == "hia_local" else \
                exact_learning.last_row_credit_from_retained_weights(
                    [values_q24[12*i:12*(i+1)] for i in range(16)], geometry[index]["weights"])
            transformed.append({"residual_source_id": row["window_id"], "credit_source_id": row["window_id"],
                                "score_q24": row["score_q24"], "target": row["target"], "phi_q24": phi})
    output = []
    for i, (row, credit) in enumerate(zip(rows, transformed, strict=True)):
        source_index = (i+1) % 16 if arm == "shuffled_credit" else i
        source = rows[source_index]
        require(credit["residual_source_id"] == row["window_id"]
                and credit["credit_source_id"] == source["window_id"]
                and credit["score_q24"] == row["score_q24"] and credit["target"] == row["target"],
                "actual residual remains at the original row")
        artifact = put_json(pathlib.Path(directory) / f"CREDIT_{i:02}.json", {
            "schema": "hepta.learn.har.a4-credit.v2", "arm": arm, "batch_position": i,
            "residual_A2_call": row["original_A2_call"], "credit_native_output": source["native"]["output"],
            "credit_native_return": source["native"]["return"], "credit": credit,
            "new_model_calls": 0, "new_native_calls": 0,
        }, 65536)
        output.append({"source_id": row["source_id"], "eligibility_id": artifact["sha256"],
                       "head_id": row["current_head_id"], "score": credit["score_q24"],
                       "label": credit["target"]*Q, "phi": credit["phi_q24"], "credit_artifact": artifact})
    return output

def update_input(directory, batch, generation_parent_pin, credit_records, wire):
    require(type(batch) is ActualBatch and len(credit_records) == 16, "same actual original batch")
    profile = checked_profile(batch.facts["invocation"]["profile"])
    parent = validate_document(decode(pinned(generation_parent_pin, 65536)), profile)
    current = batch.full_head
    require(parent["query_q24"] == current["query_q24"] and parent["key_q24"] == current["key_q24"],
            "fixed per-seed Q/K across current and generation parent")
    numbers, parent_numbers = parameters(current), parameters(parent)
    head_id, parent_id = sha(wire.pack(numbers)), sha(wire.pack(parent_numbers))
    payload = numbers[24:] + parent_numbers[24:]
    for index, record in enumerate(credit_records):
        window, call, call_pin = original_call(batch, index)
        actual = decode(pinned(record["credit_artifact"], 65536))
        require(actual["batch_position"] == index and actual["residual_A2_call"] == call_pin
                and record["head_id"] == head_id and record["score"] == call["score_q24"]
                and record["label"] == window.target*Q
                and record["phi"] == actual["credit"]["phi_q24"]
                and record["source_id"] == window.a2()["numeric_le_sha256"]
                and record["eligibility_id"] == record["credit_artifact"]["sha256"], "complete actual update record")
        require(len(record["phi"]) == 25 and record["phi"][24] == Q
                and all(type(x) is int and abs(x) <= 174762 for x in record["phi"][:24]),
                "original eligibility bounds")
        payload += [*wire.digest_words(bytes.fromhex(record["source_id"])),
                    *wire.digest_words(bytes.fromhex(record["eligibility_id"])),
                    *wire.digest_words(bytes.fromhex(head_id)), record["score"], record["label"], *record["phi"]]
    context = {"schema": "hepta.learn.har.a4-update-context.v2", "unit": batch.facts["invocation"]["unit_id"],
               "learning_generation": batch.facts["invocation"]["learning_generation"],
               "a2_input": batch.input_pin, "source_batch": batch.source_batch, "actual_current_head": batch.head_pin,
               "fixed_generation_parent": generation_parent_pin, "records": credit_records,
               "head_identity": batch.facts["head_identity"]}
    context_raw = json_bytes(context)
    raw = wire.bind_frame(wire.header(wire.UPDATE_INPUT_MAGIC, 2, bytes.fromhex(sha(context_raw)),
        bytes.fromhex(head_id), bytes.fromhex(parent_id)) + payload)
    require(len(raw) == 5584, "unchanged A1 update input")
    directory = pathlib.Path(directory)
    return {"role": "update", "input": put(directory / "INPUT.bin", raw, 8192),
            "provenance": put(directory / "INPUT_PROVENANCE.json", context_raw, 65536),
            "expected_return_u32": 592, "output_bytes": 592, "workspace_bytes": 0, "native_reserved": 1}

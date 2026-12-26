"""BVLS uses original role-bound features and actual R1 head, with no unused Reader calls."""
from dataclasses import dataclass
import pathlib
from bindings import require, integer, pinned, pin, decode, sha, json_bytes, put, put_json
from head_artifacts import checked_profile, validate_document
from raw_projection import original_invocation
from native_inputs import parameters, coordinates
from training_binding import TrainingRole, role_binding

@dataclass(frozen=True)
class ActualParent:
    input_pin: dict
    facts: dict
    head_pin: dict
    head: dict

def parent_from_original(input_pin, qualification_pin, references, *, capacity_config):
    facts = original_invocation(input_pin, qualification_pin, references["a2_retained_checker"],
                                capacity_config=capacity_config)
    inv = facts["invocation"]
    require(inv["mode"] in ("owned_chunk", "owner_head_readback")
            and inv["phase"] in ("validation_parent", "next_use")
            and inv["arm"] == "box_lsq", "actual ordinary parent before fit, never E")
    root = pathlib.Path(inv["output_directory"])
    head_pin = pin(root / "SELECTED_HEAD.bytes", 65536)
    head = validate_document(decode(pinned(head_pin, 65536)), checked_profile(inv["profile"]))
    return ActualParent(dict(input_pin), facts, head_pin, head)

@dataclass(frozen=True)
class FeatureBatch:
    parent: ActualParent
    training: TrainingRole
    original_binding: dict
    binding_pin: dict

    def source(self, ordinal):
        integer(ordinal, 0, 255, "original whole-file feature ordinal")
        require(decode(pinned(self.binding_pin, 65536)) == self.original_binding,
                "exact original batch binding")
        return self.training.windows[ordinal]

def begin_features(directory, parent, training):
    require(type(parent) is ActualParent and type(training) is TrainingRole,
            "actual original R1 parent and whole training role")
    binding = role_binding(training)
    inv = parent.facts["invocation"]
    require(training.generation == inv["learning_generation"], "T1 for gen1 and G2 for gen2")
    value = {"schema": "hepta.learn.har.a4-bvls-feature-batch.v2",
             "unit": inv["unit_id"], "learning_generation": training.generation,
             "training_role": binding, "actual_parent_input": parent.input_pin,
             "actual_parent_result": parent.facts["raw_result"],
             "actual_head_payload": parent.head_pin, "head_identity": parent.facts["head_identity"],
             "feature_order": "all256 original JSONL rows without permutation",
             "training_Reader_calls": 0}
    record = put_json(pathlib.Path(directory) / "FEATURE_BATCH_BINDING.json", value, 65536)
    return FeatureBatch(parent, training, value, record)

def feature_input(directory, batch, ordinal, wire):
    require(type(batch) is FeatureBatch, "original BVLS feature batch")
    parent, window = batch.parent, batch.source(ordinal)
    inv = parent.facts["invocation"]
    profile = checked_profile(inv["profile"])
    require(window.original["normalizer_sha256"] == profile["encodings"]["normalizer"]["sha256"]
            and window.original["archive_sha256"] == profile["source_archive_sha256"],
            "same shared normalization and original archive")
    values, numbers = coordinates(list(window.values)), parameters(parent.head)
    require(sha(wire.pack(numbers)) == parent.facts["head_identity"]["numeric_49_i64_le_sha256"],
            "actual full decoded numerical head")
    context = {
        "schema": "hepta.learn.har.a4-feature-context.v2", "unit": inv["unit_id"],
        "learning_generation": inv["learning_generation"], "feature_batch": batch.binding_pin,
        "actual_parent_input": parent.input_pin, "actual_parent_result": parent.facts["raw_result"],
        "actual_head_payload": parent.head_pin, "head_identity": parent.facts["head_identity"],
        "window": window.a2(), "ordinal": ordinal,
        "actual_reader_result_for_this_training_row": None, "training_Reader_calls_for_this_row": 0,
        "basis": "actual R1 parent/head plus original curator input; not a Reader prediction",
    }
    context_raw = json_bytes(context)
    raw = wire.bind_frame(wire.header(wire.ELIG_INPUT_MAGIC, 1,
        bytes.fromhex(sha(context_raw)), bytes.fromhex(sha(wire.pack(numbers))),
        bytes.fromhex(sha(wire.pack(values)))) + numbers + values)
    require(len(raw) == 2120, "same eligibility ABI")
    directory = pathlib.Path(directory)
    return {"role": "eligibility", "input": put(directory / "INPUT.bin", raw, 8192),
            "provenance": put(directory / "INPUT_PROVENANCE.json", context_raw, 65536),
            "expected_return_u32": 1736, "output_bytes": 1736, "workspace_bytes": 0, "native_reserved": 1}

def returned_features(batch, ordinal, native, wire):
    require(type(batch) is FeatureBatch, "original typed batch")
    parent, window = batch.parent, batch.source(ordinal)
    raw, output = pinned(native["input"], 8192), pinned(native["output"], 8192)
    context_raw = pinned(native["provenance"], 65536)
    context, words = decode(context_raw), wire.words(raw)
    numbers, values = parameters(parent.head), list(window.values)
    inv = parent.facts["invocation"]
    require(context["schema"] == "hepta.learn.har.a4-feature-context.v2"
            and context["unit"] == inv["unit_id"]
            and context["learning_generation"] == batch.training.generation
            and context["feature_batch"] == batch.binding_pin
            and context["actual_parent_input"] == parent.input_pin
            and context["actual_parent_result"] == parent.facts["raw_result"]
            and context["actual_head_payload"] == parent.head_pin
            and context["head_identity"] == parent.facts["head_identity"]
            and context["window"] == window.a2() and context["ordinal"] == ordinal
            and context["actual_reader_result_for_this_training_row"] is None
            and context["training_Reader_calls_for_this_training_row"] == 0, "actual R1/source feature-only origin")
    require(native["role"] == "eligibility" and native["native_confirmed"] == 1
            and [wire.signed(x) for x in words[24:73]] == numbers
            and [wire.signed(x) for x in words[73:]] == values
            and words[12:16] == wire.digest_words(bytes.fromhex(sha(context_raw)))
            and words[16:20] == wire.digest_words(bytes.fromhex(sha(wire.pack(numbers))))
            and words[20:24] == wire.digest_words(bytes.fromhex(sha(wire.pack(values)))),
            "actual full numbers consumed by native input")
    returned = decode(pinned(native["return"], 32768))
    require(returned["native_confirmed"] == 1 and returned["return_u32"] == 1736
            and bytes.fromhex(returned["source_after_hex"])[32:-32] == raw
            and bytes.fromhex(returned["output_after_hex"])[32:-32] == output,
            "literal original return, not caller features")
    data = wire.decode_eligibility(raw, output)
    return {"window_id": window.original["id"], "x_q24": values, "target": window.target,
            "current_head_id": sha(wire.pack(numbers)), "native": native,
            "weights": data["weights"], "phi_q24": data["phi"], "score_q24": None,
            "actual_parent_result": parent.facts["raw_result"], "feature_batch": batch.binding_pin,
            "training_Reader_calls": 0}

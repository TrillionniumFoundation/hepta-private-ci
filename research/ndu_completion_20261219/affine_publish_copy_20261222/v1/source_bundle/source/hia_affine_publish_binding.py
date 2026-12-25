"""One fixed f0 publication window; no general decoder or whole-function claim."""
from hashlib import sha256

from .hia_safe_core import require
from .hia_affine_leaf_binding import PINS, bind_retained_affine

PROFILE = "hia.affine-retained-flat.publish-copy.x86_64.v1"
SCHEMA = "hepta.hia.affine-publish-copy-validation.v1"
START, GUARD, CLD, REP, END = 7959, 8038, 8157, 8158, 8160
TEXT_SHA256 = "d1c0a5f9fe4092859f6ad0ec9fbed9b6b59ea49be2e8b9cd25e322d5b8e244b0"
FRAME_BYTES, COPY_BYTES, SOURCE_OFFSET = 3376, 256, 32
REFERENCE_SOURCES = {
    "hepta/hia_program.py": "76a222745e13fe29825a661be206243f137ada7b57292b07ab7513a40146fb92",
    "hepta/hia_opcodes.py": "05d09dad1057b9a929389ac80de1fddf533652e63160434ace41818c22f0289b",
    "hepta/hia_program_runtime.py": "ce39be78627f253447f1d4e4b3272ba6689c594c31b22e3be204b1fcfea2ca56",
}
LIMITS = {
    "window_bytes": 201, "decoded_instructions": 40,
    "prefix_states": 16, "prefix_steps": 256, "copy_iterations": 256,
    "word_bits": 64, "memory_byte_bits": 8, "private_stack_bytes": 4096,
    "queries": 12, "query_bytes_each": 1048576, "solver_query_ms": 20000,
    "timeout_ms": 60000, "proof_output_files": 40,
    "proof_output_bytes": 18874368, "solver_version": "4.15.4",
}
# (absolute PC, literal bytes, independent local operation, operands).
# The byte template is fixed to the retained image, not emitted by this checker.
TEMPLATE = (
    (7959, "488b8598f6ffff", "load", ['rax',-2408]),
    (7966, "48898588f6ffff", "store", [-2424,'rax']),
    (7973, "488b8590f6ffff", "load", ['rax',-2416]),
    (7980, "48898580f6ffff", "store", [-2432,'rax']),
    (7987, "48b80000000000000000", "imm", ['rax',0]),
    (7997, "48898570f6ffff", "store", [-2448,'rax']),
    (8004, "48b82000000000000000", "imm", ['rax',32]),
    (8014, "48898560f6ffff", "store", [-2464,'rax']),
    (8021, "48b80001000000000000", "imm", ['rax',256]),
    (8031, "48898550f6ffff", "store", [-2480,'rax']),
    (8038, "488b85a8f6ffff", "load", ['rax',-2392]),
    (8045, "488b8d70f6ffff", "load", ['rcx',-2448]),
    (8052, "4839c1", "cmp", ['rcx','rax']),
    (8055, "7602", "jbe", [8059]),
    (8057, "0f0b", "ud2", []),
    (8059, "4829c8", "sub", ['rax','rcx']),
    (8062, "488b8d50f6ffff", "load", ['rcx',-2480]),
    (8069, "4839c1", "cmp", ['rcx','rax']),
    (8072, "7602", "jbe", [8076]),
    (8074, "0f0b", "ud2", []),
    (8076, "488b8588f6ffff", "load", ['rax',-2424]),
    (8083, "488b8d60f6ffff", "load", ['rcx',-2464]),
    (8090, "4839c1", "cmp", ['rcx','rax']),
    (8093, "7602", "jbe", [8097]),
    (8095, "0f0b", "ud2", []),
    (8097, "4829c8", "sub", ['rax','rcx']),
    (8100, "488b8d50f6ffff", "load", ['rcx',-2480]),
    (8107, "4839c1", "cmp", ['rcx','rax']),
    (8110, "7602", "jbe", [8114]),
    (8112, "0f0b", "ud2", []),
    (8114, "4885c9", "test", ['rcx','rcx']),
    (8117, "0f8425000000", "je", [8160]),
    (8123, "488bbda0f6ffff", "load", ['rdi',-2400]),
    (8130, "488bb580f6ffff", "load", ['rsi',-2432]),
    (8137, "488b8570f6ffff", "load", ['rax',-2448]),
    (8144, "4801c7", "add", ['rdi','rax']),
    (8147, "488b8560f6ffff", "load", ['rax',-2464]),
    (8154, "4801c6", "add", ['rsi','rax']),
    (8157, "fc", "cld", []),
    (8158, "f3a4", "rep_movsb", []),
)


def decode_window(text):
    require(type(text) is bytes and len(text) == END-START,
            "publication window extent")
    cursor, instructions = START, {}
    for pc, literal, op, args in TEMPLATE:
        raw = bytes.fromhex(literal)
        require(pc == cursor and text[pc-START:pc-START+len(raw)] == raw,
                "publication exact instruction bytes")
        instructions[pc] = (op, tuple(args), pc+len(raw))
        cursor += len(raw)
    require(cursor == END and len(instructions) == 40
            and sha256(text).hexdigest() == TEXT_SHA256,
            "publication exact complete template")
    boundaries = set(instructions) | {END}
    for pc, (op, args, nextpc) in instructions.items():
        if op in {"jbe", "je"}:
            raw = text[pc-START:nextpc-START]
            relative = int.from_bytes(raw[1:] if op == "jbe" else raw[2:],
                                      "little", signed=True)
            require(nextpc+relative == args[0] and args[0] in boundaries
                    and args[0] > pc, "publication exact forward branch")
    require(instructions[CLD] == ("cld", (), REP)
            and instructions[REP] == ("rep_movsb", (), END),
            "publication final direction and byte-copy instructions")
    return instructions


def source_layout(function):
    definitions = []
    for block in function["blocks"]:
        for value in block["params"]+[v for op in block["ops"] for v in op["out"]]:
            require(value["name"] not in definitions, "publication duplicate SSA name")
            definitions.append(value["name"])
    require(definitions == ["v"+str(i) for i in range(174)],
            "fixed f0 first-encounter definitions")
    # This maps the block-entry correspondence to inspected frame operands.
    # It is not a proof that the preceding caller establishes these values.
    slots = {name: -16*(i+2) for i, name in enumerate(definitions)}
    wanted = {"v148": -2400, "v149": -2416, "v150": -2432,
              "v151": -2448, "v152": -2464, "v153": -2480}
    require(all(slots[k] == v for k, v in wanted.items()),
            "publication six fixed value slots")
    return wanted


def bind_publication(payload, checkpoint):
    checked, _leaves, compiler_pins = bind_retained_affine(payload, checkpoint)
    require(all(compiler_pins.get(p) == h for p,h in REFERENCE_SOURCES.items()),
            "publication actual Core/reference consumer provenance")
    function = checked.as_dict()["functions"][0]
    require(function["name"] == "f0"
            and [p["type"] for p in function["params"]] == ["readbuf", "mutbuf", "mutbuf"]
            and function["returns"] == ["u32"], "publication original entry ABI")
    slots = source_layout(function)
    blocks = [b for b in function["blocks"] if b["id"] == "bPublish"]
    require(len(blocks) == 1, "publication unique original source block")
    block = blocks[0]
    require([(v["name"],v["type"]) for v in block["params"]] ==
            [("v147","readbuf"),("v148","mutbuf"),("v149","mutbuf")],
            "publication original block arguments")
    expected = [
        ("borrow.read", [("v150","readbuf")], ["v149"], {}),
        ("const", [("v151","usize")], [], {"value":0}),
        ("const", [("v152","usize")], [], {"value":32}),
        ("const", [("v153","usize")], [], {"value":256}),
        ("buffer.copy_range", [], ["v148","v150","v151","v152","v153"], {}),
        ("loan.end", [], ["v150"], {}),
    ]
    observed = [(o["op"], [(v["name"],v["type"]) for v in o["out"]],
                 o["args"], o["attrs"]) for o in block["ops"][:6]]
    require(observed == expected and len(block["ops"]) == 10,
            "publication original borrow/constants/copy/loan-end")
    image = payload["image"]
    prefix = b"\x55\x48\x89\xe5\x48\x81\xec"+FRAME_BYTES.to_bytes(4,"little")
    require(image[78:89] == prefix, "publication original f0 frame")
    code = decode_window(image[START:END])
    checkpoint()
    subject = {
        "full_source_sha256": PINS["source"][1],
        "full_flat_image_sha256": PINS["image"][1],
        "canonical_core_sha256": checked.sha256,
        "function": "f0", "block": "bPublish", "range": [START, END],
        "text_bytes": END-START, "text_sha256": TEXT_SHA256,
        "decoded_instructions": len(code), "frame_bytes": FRAME_BYTES,
        "entry_slots": slots, "source_offset": SOURCE_OFFSET, "copy_bytes": COPY_BYTES,
        "entry_correspondence_and_reachability_proved": False,
        "reference_copy_semantics": dict(REFERENCE_SOURCES),
    }
    return checked, code, subject, compiler_pins

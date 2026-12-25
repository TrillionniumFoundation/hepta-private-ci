"""Exact post-copy f0 tail; the f3 summary remains an explicit proof premise."""
from hashlib import sha256

from .hia_safe_core import require
from .hia_affine_leaf_binding import PINS
from .hia_affine_publish_binding import bind_publication
from .hia_affine_buffer_binding import SUBJECTS, buffer_profile

PROFILE = "hia.affine-retained-flat.publish-tail.x86_64.v1"
START, CALL, CONTINUE, END = 8160, 8264, 8269, 8323
TEXT_SHA256 = "076f4e07d6a40251ad8764efd390dc2b3392700160dd018f216a7f5cdf5cc279"
FRAME_BYTES = 3376
ARGUMENT_SLOT, RESULT_SLOT = -3376, -2864
CALLEE_ENTRY, CALLEE_END = 10329, 11252
CALLEE_SHA256 = "6f5246a9414f45ebe11077d6151c5a624cdb93f579bb011c58178430af04685e"
LIMITS = {"window_bytes": 163, "decoded_instructions": 24,
          "callee_summaries": 1, "caller_frame_bytes": 3376,
          "retained_callee_private_stack_bytes": 4096,
          "argument_table_bytes": 48, "result_word_bytes": 8,
          "word_bits": 64, "memory_byte_bits": 8}
# PCs are flat-image byte offsets; native addresses also include code_base.
TEMPLATE = (
    (8160, "48b81800000000000000", "imm", ["rax",24]),
    (8170, "48898540f6ffff", "store", ["rbp",-2496,"rax"]),
    (8177, "48b80100000000000000", "imm", ["rax",1]),
    (8187, "48898530f6ffff", "store", ["rbp",-2512,"rax"]),
    (8194, "488b8590f6ffff", "load", ["rax","rbp",-2416]),
    (8201, "488985d0f2ffff", "store", ["rbp",-3376,"rax"]),
    (8208, "488b8598f6ffff", "load", ["rax","rbp",-2408]),
    (8215, "488985d8f2ffff", "store", ["rbp",-3368,"rax"]),
    (8222, "488b8540f6ffff", "load", ["rax","rbp",-2496]),
    (8229, "488985e0f2ffff", "store", ["rbp",-3360,"rax"]),
    (8236, "488b8530f6ffff", "load", ["rax","rbp",-2512]),
    (8243, "488985f0f2ffff", "store", ["rbp",-3344,"rax"]),
    (8250, "488dbdd0f2ffff", "lea", ["rdi","rbp",-3376]),
    (8257, "488db5d0f4ffff", "lea", ["rsi","rbp",-2864]),
    (8264, "e80c080000", "call", [10329]),
    (8269, "488b85d0f4ffff", "load", ["rax","rbp",-2864]),
    (8276, "48898520f6ffff", "store", ["rbp",-2528,"rax"]),
    (8283, "48b80001000000000000", "imm", ["rax",256]),
    (8293, "48898510f6ffff", "store", ["rbp",-2544,"rax"]),
    (8300, "488b8510f6ffff", "load", ["rax","rbp",-2544]),
    (8307, "488b95f8ffffff", "load", ["rdx","rbp",-8]),
    (8314, "48898200000000", "store", ["rdx",0,"rax"]),
    (8321, "c9", "leave", []),
    (8322, "c3", "ret", []),
)


def decode_tail(raw):
    require(type(raw) is bytes and len(raw) == END-START,
            "publication tail exact extent")
    cursor, code = START, {}
    for pc, literal, op, args in TEMPLATE:
        machine = bytes.fromhex(literal)
        require(pc == cursor and raw[pc-START:pc-START+len(machine)] == machine,
                "publication tail exact instruction")
        code[pc] = (op, tuple(args), pc+len(machine))
        cursor += len(machine)
    require(cursor == END and len(code) == 24
            and sha256(raw).hexdigest() == TEXT_SHA256,
            "publication tail complete template")
    require(code[CALL] == ("call", (CALLEE_ENTRY,), CONTINUE),
            "publication tail unique fixed f3 call")
    relative = int.from_bytes(raw[CALL-START+1:CONTINUE-START],
                              "little", signed=True)
    require(CONTINUE+relative == CALLEE_ENTRY
            and sum(op == "call" for op, _, _ in code.values()) == 1,
            "publication tail relative call target")
    require(code[8321] == ("leave", (), 8322)
            and code[8322] == ("ret", (), END),
            "publication tail exact return epilogue")
    return code


def bind_publication_tail(payload, checkpoint):
    checked, _copy_code, copy_subject, compiler_pins = bind_publication(
        payload, checkpoint)
    require(copy_subject["range"] == [7959, START],
            "tail starts at original copy continuation")
    functions = checked.as_dict()["functions"]
    main = [fn for fn in functions if fn["name"] == "f0"]
    callee = [fn for fn in functions if fn["name"] == "f3"]
    require(len(main) == len(callee) == 1, "tail unique original functions")
    block = [b for b in main[0]["blocks"] if b["id"] == "bPublish"][0]
    expected = [
        ("const", [("v154", "u64")], [], {"value": 24}),
        ("const", [("v155", "u64")], [], {"value": 1}),
        ("call", [("v156", "u64")], ["v149", "v154", "v155"],
         {"function": "f3"}),
        ("const", [("v157", "u32")], [], {"value": 256}),
    ]
    observed = [(op["op"], [(v["name"], v["type"]) for v in op["out"]],
                 op["args"], op["attrs"]) for op in block["ops"][6:]]
    require(observed == expected and block["term"]["op"] == "ret"
            and block["term"].get("values") == ["v157"],
            "tail complete source operations and return")
    require(SUBJECTS["f3"]["range"] == [CALLEE_ENTRY, CALLEE_END]
            and SUBJECTS["f3"]["text_sha256"] == CALLEE_SHA256,
            "tail retained buffer summary subject")
    buffer_profile(callee[0])
    image = payload["image"]
    require(sha256(image[CALLEE_ENTRY:CALLEE_END]).hexdigest() == CALLEE_SHA256,
            "tail same actual callee body")
    code = decode_tail(image[START:END])
    checkpoint()
    subject = {
        "profile": PROFILE, "full_source_sha256": PINS["source"][1],
        "full_image_sha256": PINS["image"][1],
        "canonical_core_sha256": checked.sha256,
        "function": "f0", "block": "bPublish", "range": [START, END],
        "pc_coordinate": "flat_image_byte_offset",
        "text_bytes": END-START, "text_sha256": TEXT_SHA256,
        "decoded_instructions": len(code),
        "call": {"pc": CALL, "continuation": CONTINUE,
                 "target": CALLEE_ENTRY, "range": [CALLEE_ENTRY, CALLEE_END],
                 "text_sha256": CALLEE_SHA256},
        "frame_bytes": FRAME_BYTES,
        "frame_slots": {"work_pointer": -2416, "work_length": -2408,
                        "offset": -2496, "value": -2512,
                        "callee_result": -2528, "return_value": -2544,
                        "argument_table": ARGUMENT_SLOT,
                        "result_table": RESULT_SLOT, "outer_result_pointer": -8},
        "callee_summary_consumed": False, "new_smt_executed": False,
        "whole_f0_lowering_refinement": False,
        "caller_reachability_proved": False,
        "machine_checked_hardware_ISA_refinement": False,
        "atomic_publication_proved": False,
    }
    return checked, code, subject, compiler_pins

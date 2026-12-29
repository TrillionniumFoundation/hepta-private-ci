"""Future bounded compiler checks; this file has not been imported/executed.

Run under the next private owner's complete source/runtime admission. Return
the two verified programs for the build stage; do not assemble them again.
"""
RESEARCH_V1 = "hepta.hia.program.fp64_words_research.v1"
RESEARCH_V2 = "hepta.hia.program.fp64_words_research.v2"
RAW = "ndu_hia_div_raw_word_v1"
CHECKED = "ndu_hia_div_positive_words_v1"
DIVSD_SCRATCH_MINUS32_HEX = (
    "400fae9de0ffffff"
    "49bb801f000000000000"
    "4c899de8ffffff"
    "400fae95e8ffffff"
    "66480f6ec0"
    "66480f6ec9"
    "f20f5ec1"
    "400fae95e0ffffff"
    "66480f7ec0"
)


def check_source_contract(source_texts, publish):
    from hepta.hia_agent_assembly import assemble_program, HIAAssemblyRejected
    from hepta.hia_machine_x64 import Code
    from hepta.hia_opcodes import opcode_spec, OpcodeRejected
    from hepta.hia_schema import LATEST_CORE_SCHEMA, PRIMITIVE_FEATURES

    if (set(source_texts) != {RAW, CHECKED}
            or any(type(value) is not str for value in source_texts.values())):
        raise ValueError("two owner-admitted exact source texts required")
    raw = source_texts[RAW]
    if raw.count(RESEARCH_V2) != 1 or LATEST_CORE_SCHEMA != "hepta.hia.program.v9":
        raise AssertionError("explicit research successor and unchanged official latest")
    rows = []
    for schema in ("hepta.hia.program.v9", RESEARCH_V1):
        row = {"schema": schema, "attempted": True, "rejected": False}
        rows.append(row)
        publish("division_schema_rejection_intent", dict(row))
        try:
            assemble_program(raw.replace(RESEARCH_V2, schema, 1))
        except HIAAssemblyRejected as error:
            if error.code != "E_HIA_OPCODE":
                raise
            row.update(rejected=True, code=error.code, error=str(error))
            publish("division_schema_rejection_return", dict(row))
        else:
            raise AssertionError("old schema admitted research division")
        try:
            opcode_spec("f64.bits.div.rne", schema)
        except OpcodeRejected:
            pass
        else:
            raise AssertionError("old opcode catalog admitted research division")
    if ("fp64_div_rne_research" in PRIMITIVE_FEATURES[RESEARCH_V1]
            or "fp64_div_rne_research" not in PRIMITIVE_FEATURES[RESEARCH_V2]):
        raise AssertionError("research feature boundary")
    verified = {}
    for name in (RAW, CHECKED):
        source = source_texts[name]
        publish("division_assembly_intent", {"export": name})
        verified[name] = assemble_program(source)
        publish("division_assembly_return", {"export": name,
                                             "core_sha256": verified[name].sha256})
    publish("division_encoding_fixture_intent", {"scratch_base": "rbp", "scratch_disp": -32})
    code = Code()
    code.fp_word_rne("div", "rbp", -32)
    actual = bytes(code.data).hex()
    if actual != DIVSD_SCRATCH_MINUS32_HEX or code.relocations or code.fixups:
        raise AssertionError("complete direct DIVSD/fenv byte sequence")
    publish("division_encoding_fixture_return", {"hex": actual, "bytes": len(code.data)})
    return verified, {"schema_rejections": rows, "assembly_attempts": 4,
                      "golden_encoding_helper_calls": 1, "target_native_calls": 0}

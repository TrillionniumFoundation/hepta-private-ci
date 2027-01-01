"""Explicit, hosted producer for one pure unsigned u8 SysV leaf function.

The caller supplies every SSA register assignment.  This API neither searches
for a plan nor changes the ordinary backend or MCP producer.  Intermediates
represent their low eight bits; the final RAX is normalized once.  Only the
listed wrapping/bitwise operations commute with that projection.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import tempfile
import time

from .artifact_publication import publish_verified, verify_published, withdraw_own_link
from .hia_machine_elf import write_elf_object
from .hia_machine_x64 import Code
from .hia_program import HIAProgramRejected, _decode, verify_program
from .native_tool_identity import digest_executable


PLAN_SCHEMA = "hepta.hia.scalar-leaf-plan.v1"
PROFILE = "hepta.hia.pure-u8-sysv-leaf.x86_64.v1"
PLAN_SCHEMA_V2 = "hepta.hia.scalar-leaf-plan.v2"
PROFILE_V2 = "hepta.hia.pure-u8-sysv-leaf.x86_64.v2"
INSTRUCTION_PROFILE_V2 = "hia.safe-core.pure-u8-scalar-leaf.immediate-alu.v1"
TARGET = "x86_64-unknown-linux-gnu"
VALUE_REGISTERS = ("r8", "r9", "rdx")
OPERATIONS = frozenset({"const", "int.add.wrap", "int.sub.wrap", "int.mul.wrap",
                        "bit.and", "bit.or", "bit.xor", "bit.not"})
_IMMEDIATE_ACTIONS = {"int.add.wrap": "add", "int.sub.wrap": "sub",
                      "bit.and": "and", "bit.or": "or", "bit.xor": "xor"}
_SELECTORS = tuple("HEPTA_HIA_" + name + "_MANIFEST" for name in (
    "MACHINE_PLAN", "CORE_LOWERING", "CORE_EMITTER", "BYTE_WRAPPER",
    "MACHINE_ENCODING", "MACHINE_STATE", "MACHINE_INSTRUCTIONS", "MACHINE_OBJECT"))
_RESERVED_EXPORTS = frozenset({"_init", "_fini", "_DYNAMIC", "_GLOBAL_OFFSET_TABLE_",
                              "__gmon_start__", "__cxa_finalize", "__dso_handle",
                              "_ITM_registerTMCloneTable", "_ITM_deregisterTMCloneTable"})


class ScalarLeafRejected(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ScalarLeafRejected("E_HIA_SCALAR_LEAF: " + message)


def _hosted_producer():
    """Do not silently ignore an operator's selected backend controller."""
    require(not any(os.environ.get(name) for name in _SELECTORS),
            "this leaf producer has no native-helper composition profile")
    from .hia_byte_wrapper_selection import active_byte_wrapper
    from .hia_core_emitter_selection import active_core_emitter
    from .hia_core_lowering_selection import active_core_lowering
    from .hia_machine_object_selection import active_machine_object
    from .hia_machine_plan import _selected_owner as selected_plan
    from .hia_machine_x64 import native_implementation_identity
    require(all(owner() is None for owner in (active_byte_wrapper, active_core_emitter,
            active_core_lowering, active_machine_object, selected_plan)) and
            native_implementation_identity() == b"",
            "this leaf producer cannot run within a selected native backend scope")


def _implementation_hash():
    # The shared encoder, object writer, capture and publication dependencies
    # retain the existing backend custody identity.  Bind this new lowering too.
    from .hia_program_native import _implementation_hash as backend_hash
    return sha256(Path(__file__).read_bytes() + b"\0" + backend_hash().encode("ascii")).hexdigest()


def _scope(checked):
    require(checked.structured_bytes is None, "explicit primitive Core is required")
    document = checked.as_dict()
    require(document["schema"] in {"hepta.hia.program.v" + str(i) for i in range(1, 9)} and
            len(document["functions"]) == 1, "one primitive Core function is required")
    fn = document["functions"][0]
    require(fn["name"] not in _RESERVED_EXPORTS, "loader-reserved export is not a leaf entry")
    require(len(fn["params"]) == 1 and fn["params"][0]["type"] == "u8" and
            fn["returns"] == ["u8"] and fn["effects"] == [] and len(fn["blocks"]) == 1,
            "leaf v1 requires one u8 parameter/result, no effects and one block")
    block = fn["blocks"][0]
    require(block["id"] == fn["entry"] and block["params"] == fn["params"] and
            block["term"]["op"] == "ret" and len(block["term"]["values"]) == 1 and
            len(block["ops"]) <= 64, "leaf v1 requires one bounded straight-line return")
    require(all(op["op"] in OPERATIONS and len(op["out"]) == 1 and
                op["out"][0]["type"] == "u8" for op in block["ops"]),
            "operation or type is outside the pure u8 leaf profile")
    return fn, block


def _plan(checked, supplied, block):
    try:
        plan, _ = _decode(supplied)
    except HIAProgramRejected as exc:
        raise ScalarLeafRejected("E_HIA_SCALAR_LEAF: bounded plain JSON plan required") from exc
    require(type(plan) is dict, "leaf plan must be a plain JSON object")
    version2 = plan.get("schema") == PLAN_SCHEMA_V2
    fields = {"schema", "profile", "core_sha256", "value_registers"}
    if version2:
        fields.update({"constant_forms", "operation_forms"})
    require(set(plan) == fields,
            "leaf plan has missing or unreviewed fields")
    require(plan["schema"] == (PLAN_SCHEMA_V2 if version2 else PLAN_SCHEMA) and
            plan["profile"] == (PROFILE_V2 if version2 else PROFILE) and
            plan["core_sha256"] == checked.sha256, "leaf plan profile or Core identity differs")
    mapping = plan["value_registers"]
    starts = {p["name"]: 0 for p in block["params"]}
    for position, op in enumerate(block["ops"], 1):
        starts[op["out"][0]["name"]] = position
    require(type(mapping) is dict and set(mapping) == set(starts) and
            all(type(reg) is str and reg in VALUE_REGISTERS for reg in mapping.values()),
            "every SSA definition needs an explicit r8/r9/rdx assignment")
    ends = dict(starts)
    for position, op in enumerate(block["ops"], 1):
        for value in op["args"]:
            ends[value] = position
    ends[block["term"]["values"][0]] = len(block["ops"]) + 1
    for reg in VALUE_REGISTERS:
        intervals = sorted((starts[v], ends[v], v) for v in starts if mapping[v] == reg)
        require(all(left[1] < right[0] for left, right in zip(intervals, intervals[1:])),
                "interfering SSA definitions share " + reg)
    if version2:
        _instruction_choices(plan, block)
    return plan


def _instruction_choices(plan, block):
    """Admit explicit forms only; never infer a profitable rewrite or alias."""
    definitions = {op["out"][0]["name"]: op for op in block["ops"]}
    constants = {name: op["attrs"]["value"] for name, op in definitions.items() if op["op"] == "const"}
    constant_forms, operation_forms = plan["constant_forms"], plan["operation_forms"]
    require(type(constant_forms) is dict and set(constant_forms) == set(constants) and
            all(type(form) is str and form in {"materialize64", "embedded_only"}
                for form in constant_forms.values()),
            "v2 requires an explicit form for every constant")
    require(type(operation_forms) is dict and set(operation_forms) == set(definitions) - set(constants) and
            all(type(form) is str and form in {"register", "rhs_simm8", "rhs_simm32"}
                for form in operation_forms.values()),
            "v2 requires an explicit form for every nonconstant operation")
    for name, form in operation_forms.items():
        if form == "register":
            continue
        op = definitions[name]
        require(op["op"] in _IMMEDIATE_ACTIONS and len(op["args"]) == 2 and op["args"][1] in constants,
                "an immediate form needs a supported operation and an actual constant RHS")
        literal = constants[op["args"][1]]
        require(type(literal) is int and 0 <= literal <= (127 if form == "rhs_simm8" else 255),
                "the selected signed immediate must represent the u8 literal exactly")
    for name, form in constant_forms.items():
        if form != "embedded_only":
            continue
        require(name not in block["term"]["values"], "an embedded constant cannot be returned")
        for output, op in definitions.items():
            for index, value in enumerate(op["args"]):
                if value == name:
                    require(index == 1 and operation_forms[output] in {"rhs_simm8", "rhs_simm32"},
                            "every embedded constant use must be an explicitly selected immediate RHS")


@dataclass(frozen=True)
class ScalarLeafMachine:
    object_bytes: bytes
    text_bytes: bytes
    core_sha256: str
    input_sha256: str
    plan_bytes: bytes
    implementation_sha256: str
    export: str
    profile: str = PROFILE
    target: str = TARGET
    scalar_instruction_profile: str | None = None


def emit_scalar_leaf(program, *, machine_plan):
    """Emit one explicitly assigned, relocation-free function; no proof claim."""
    _hosted_producer()
    checked = verify_program(program)
    fn, block = _scope(checked)
    plan = _plan(checked, machine_plan, block)
    identity = _implementation_hash()
    registers = plan["value_registers"]
    version2 = plan["schema"] == PLAN_SCHEMA_V2
    constants = {op["out"][0]["name"]: op["attrs"]["value"] for op in block["ops"] if op["op"] == "const"}
    code = Code()
    code.mov_rr(registers[fn["params"][0]["name"]], "rdi")
    binary = {"int.add.wrap": code.add, "int.sub.wrap": code.sub,
              "int.mul.wrap": code.imul, "bit.and": code.and_, "bit.or": code.or_, "bit.xor": code.xor}
    for op in block["ops"]:
        output = op["out"][0]["name"]
        destination = registers[output]
        if op["op"] == "const":
            if not version2 or plan["constant_forms"][output] == "materialize64":
                code.mov_imm(destination, op["attrs"]["value"])
        else:
            code.mov_rr(destination, registers[op["args"][0]])
            form = plan["operation_forms"][output] if version2 else "register"
            if form != "register":
                immediate = Code(alu_immediate="imm8_if_exact" if form == "rhs_simm8" else "imm32")
                immediate.alu_imm(_IMMEDIATE_ACTIONS[op["op"]], destination, constants[op["args"][1]])
                encoded, pending = immediate.finalize()
                require(pending == [], "a scalar immediate must not have relocations")
                code.emit(encoded)
            elif op["op"] == "bit.not":
                code.bitnot(destination)
            else:
                binary[op["op"]](destination, registers[op["args"][1]])
    code.mov_rr("rax", registers[block["term"]["values"][0]])
    code.alu_imm("and", "rax", 255)
    code.ret()
    text, relocations = code.finalize()
    require(relocations == [] and len(text) <= 65536, "leaf emission exceeded its machine profile")
    obj = write_elf_object(text, [{"name": fn["name"], "offset": 0, "size": len(text), "global": True}], [])
    _hosted_producer()
    require(identity == _implementation_hash(), "leaf producer source changed during emission")
    return ScalarLeafMachine(obj, text, checked.sha256, checked.input_sha256,
                             json.dumps(plan, sort_keys=True, separators=(",", ":")).encode("utf-8"),
                             identity, fn["name"], profile=PROFILE_V2 if version2 else PROFILE,
                             scalar_instruction_profile=INSTRUCTION_PROFILE_V2 if version2 else None)


def build_verified_scalar_leaf(program, output, *, machine_plan, linker="ld", timeout_ms=15000,
                               timeout_seconds=60, query_directory=None, command_log=None):
    """Link, independently validate, then publish; never load or execute.

    The ordinary MCP emitter does not select this API.  Shared linkage uses
    GNU ld directly on the generated object, without libc or CRT inputs.
    The caller owns the bounded total deadline, including preparation/proof.
    """
    require(type(timeout_seconds) in (int, float) and 0 < timeout_seconds <= 60,
            "total build budget must be in (0,60] seconds")
    deadline = time.monotonic() + timeout_seconds
    require(type(timeout_ms) is int and 100 <= timeout_ms <= 60000,
            "proof timeout must be 100..60000 milliseconds")
    require(command_log is None or type(command_log) is list, "command log must be a plain list")

    def remaining(maximum):
        budget = min(maximum, deadline - time.monotonic())
        require(budget > 0, "total leaf build deadline exhausted")
        return budget

    from .hia_program_native import _host, _read_artifact, _run_logged
    from .hia_safe_core import _checker_source_identity, validate_safe_core_artifact
    from .hia_safe_core_leaf_elf import LEAF_LAYOUT
    _hosted_producer()
    checked = verify_program(program)
    _, block = _scope(checked)
    plan = _plan(checked, machine_plan, block)
    image = emit_scalar_leaf(checked, machine_plan=plan)
    host = _host()
    require(host["system"] == "Linux" and host["machine"].lower() in {"x86_64", "amd64"} and
            host["byteorder"] == "little" and all(host[k] == 64 for k in ("pointer_bits", "long_bits", "size_t_bits")),
            "leaf shared linkage requires Linux x86-64 LP64")
    destination = Path(os.path.abspath(output))
    require(not destination.exists() and not destination.is_symlink() and destination.parent.is_dir(),
            "output must be a new path in an existing directory")
    found = shutil.which(linker)
    require(found is not None, "GNU ld is required")
    tool = Path(found).resolve()
    digest = digest_executable(tool)
    version = _run_logged([str(tool), "--version"], command_log=command_log,
                          timeout=remaining(10), stdout_limit=65536, stderr_limit=65536)
    require(version.returncode == 0 and version.stdout.startswith("GNU ld "), "only GNU ld is admitted")
    flags = ["-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack", "-z", "relro",
             "-z", "now", "--build-id=none", "--hash-style=both"]
    with tempfile.TemporaryDirectory(prefix=".hia-scalar-leaf-", dir=destination.parent) as directory:
        obj, candidate = Path(directory) / "leaf.o", Path(directory) / "leaf.so"
        obj.write_bytes(image.object_bytes)
        result = _run_logged([str(tool), *flags, str(obj), "-o", str(candidate)], command_log=command_log,
                             timeout=remaining(60), stdout_limit=65536, stderr_limit=1048576)
        require(result.returncode == 0, "GNU ld rejected the leaf object: " + result.stderr[:3000])
        data = _read_artifact(candidate)
        budget = min(timeout_ms, int(remaining(60) * 1000))
        require(budget >= 100, "insufficient remaining total budget for leaf validation")
        validation = validate_safe_core_artifact(checked, image.object_bytes, data,
            timeout_ms=budget, query_directory=query_directory, artifact_layout=LEAF_LAYOUT,
            scalar_instruction_profile=image.scalar_instruction_profile)

        def recheck():
            _hosted_producer()
            require(image == emit_scalar_leaf(checked, machine_plan=plan) and digest == digest_executable(tool),
                    "leaf producer, plan or linker changed during build")
            require(validation["checker"]["source_identity"] == _checker_source_identity(),
                    "leaf checker source changed before publication completed")
            remaining(60)

        recheck()
        published = publish_verified(candidate, destination, data)
        try:
            recheck()
            verify_published(candidate, destination, data)
            remaining(60)
        except BaseException:
            withdraw_own_link(candidate, destination)
            raise
    report = {"schema": "hepta.hia.scalar-leaf-build.v2" if image.scalar_instruction_profile else
                        "hepta.hia.scalar-leaf-build.v1", "ok": True, "profile": image.profile,
            "status": "smt_validated_not_executed", "output": str(destination), "target": TARGET,
            "core_sha256": checked.sha256, "input_sha256": checked.input_sha256,
            "machine_plan_sha256": sha256(image.plan_bytes).hexdigest(),
            "implementation_sha256": image.implementation_sha256,
            "object_sha256": sha256(image.object_bytes).hexdigest(),
            "machine_text_sha256": sha256(image.text_bytes).hexdigest(), "machine_text_bytes": len(image.text_bytes),
            "artifact_sha256": published["sha256"], "artifact_bytes": published["bytes"],
            "exports": [image.export], "validation": validation, "build_host": host,
            "toolchain": {"path": str(tool), "sha256": digest, "version": version.stdout.splitlines()[0],
                          "role": "link_generated_zero_import_object_only"}, "flags": flags,
            "claims": {"direct_machine_code": True, "explicit_complete_register_plan": True,
                       "implicit_profitability_optimizer_used": False, "assembler_used": False,
                       "external_linker_used": True, "native_execution_qualified": False,
                       "self_hosted": False, "whole_language_soundness_proved": False}}
    if image.scalar_instruction_profile is not None:
        report["scalar_instruction_profile"] = image.scalar_instruction_profile
        report["claims"]["explicit_complete_instruction_plan"] = True
    return report

"""Construct an isolated, explicitly named research checker; never edit installation."""

import argparse
import ast
import difflib
import hashlib
import json
from pathlib import Path

PINNED = {
    "hia_safe_core.py": "fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78",
    "hia_safe_core_x64.py": "dc28de7fed8e351147e6d976f93faebb14ac105b585b81ee96094a907a0058d9",
}
VERSION = "ce99.checked-shifts.r1"


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("source anchor must occur exactly once: " + old[:100])
    return text.replace(old, new, 1)


def core_candidate(text):
    changes = [
        ('SCHEMA = "hepta.hia.safe-core-machine-validation.v1"', '''# Isolated research candidate: no installed profile or authority is changed.
RESEARCH_VERSION = "ce99.checked-shifts.r1"
RESEARCH_PROFILE = "hia.research.ce99.unsigned-acyclic-scalar-checked-shifts.x86_64.r1"
RESEARCH_ARTIFACT_PROFILE = "hia.research.ce99.unsigned-acyclic-scalar-checked-shifts.supplied-elf.x86_64.r1"
SCHEMA = "hepta.hia.safe-core-machine-validation.v1"'''),
        ('SCALAR_CALL_OPERATIONS = OPERATIONS - {"buffer.len", "buffer.load", "buffer.store"}',
         'SCALAR_CALL_OPERATIONS = OPERATIONS - {"buffer.len", "buffer.load", "buffer.store"}\n'
         'RESEARCH_OPERATIONS = SCALAR_CALL_OPERATIONS | {"int.shl.checked", "int.shr.checked"}'),
        ('def _profile_configuration(profile_version):\n', '''def _profile_configuration(profile_version):
    if type(profile_version) is str and profile_version == RESEARCH_VERSION:
        return RESEARCH_PROFILE, RESEARCH_ARTIFACT_PROFILE, WIDTHS
'''),
        ('    fn = document["functions"][0]\n    if image is not None:', '''    fn = document["functions"][0]
    if profile_version == RESEARCH_VERSION:
        require(document["schema"] == "hepta.hia.program.v8" and
                all(p["type"] in WIDTHS for p in fn["params"]) and
                set(fn["effects"]) <= {"trap"},
                "research checked-shift profile requires primitive v8 unsigned scalars and trap-only effects")
    if image is not None:'''),
        ('require(op["op"] in (OPERATIONS_V3 if profile_version == 3 else OPERATIONS),',
         'require(op["op"] in (RESEARCH_OPERATIONS if profile_version == RESEARCH_VERSION else\n'
         '                                 OPERATIONS_V3 if profile_version == 3 else OPERATIONS),'),
        ('                elif name == "int.mul.wrap":\n'
         '                    value = self.normalized(args[0] * args[1], typ)\n', '''                elif name == "int.mul.wrap":
                    value = self.normalized(args[0] * args[1], typ)
                elif name in ("int.shl.checked", "int.shr.checked"):
                    # Core checks the FULL normalized unsigned count.
                    # Legal left shifts wrap; lost high bits do not trap.
                    left, count = args
                    trap = z.UGE(count, self.bv(self.widths[typ]))
                    value = self.normalized(left << count if name == "int.shl.checked"
                                            else z.LShR(left, count), typ)
'''),
        ('    _, artifact_profile, widths = _profile_configuration(profile_version)\n', '''    _, artifact_profile, widths = _profile_configuration(profile_version)
    if profile_version == RESEARCH_VERSION:
        require(artifact_layout is None and scalar_instruction_profile is None and
                foreign_buffer_exports == (),
                "research checked-shift profile only admits the ordinary scalar supplied ELF layout")
'''),
        ('                       selfhost_u32_arithmetic_forms=hia_source_u32_calls)\n',
         '                       selfhost_u32_arithmetic_forms=hia_source_u32_calls,\n'
         '                       checked_shift_forms=profile_version == RESEARCH_VERSION)\n'),
        ('        claims = dict(CLAIMS) if complete else {}\n', '''        claims = dict(CLAIMS) if complete else {}
        if profile_version == RESEARCH_VERSION and complete:
            claims.update(unsigned_checked_shifts_modeled=True,
                          full_core_count_checked_before_machine_count_mask=True,
                          cl_count_zero_preserves_cf_zf_in_model=True)
'''),
        ('                "artifact_input_profile": artifact_profile,\n',
         '                "artifact_input_profile": artifact_profile,\n'
         '                **({"research_candidate": RESEARCH_VERSION, "installed_profile_changed": False}\n'
         '                   if profile_version == RESEARCH_VERSION else {}),\n'),
    ]
    for old, new in changes:
        text = replace_once(text, old, new)
    return text


def machine_candidate(text):
    changes = [
        ('\n           selfhost_u32_arithmetic_forms=False):\n',
         '\n           selfhost_u32_arithmetic_forms=False, checked_shift_forms=False):\n'),
        ('    result, pc = {}, 0\n',
         '    require(type(checked_shift_forms) is bool, "explicit checked-shift instruction profile required")\n'
         '    result, pc = {}, 0\n'),
        ('        elif opcode == 0xc1:\n', '''        elif checked_shift_forms and opcode == 0xd3:
            mode, reg, rm, disp, group = modrm()
            require(wide and mode == 3 and high_r == 0 and group in (4, 5),
                    "unreviewed CL-count shift width, register or prefix")
            op, args = ("shl_cl" if group == 4 else "shr_cl"), (rm,)
        elif opcode == 0xc1:
'''),
        ('\n                 selfhost_u32_arithmetic_forms=False):\n',
         '\n                 selfhost_u32_arithmetic_forms=False, checked_shift_forms=False):\n'),
        ('                           selfhost_u32_arithmetic_forms=selfhost_u32_arithmetic_forms)\n',
         '                           selfhost_u32_arithmetic_forms=selfhost_u32_arithmetic_forms,\n'
         '                           checked_shift_forms=checked_shift_forms)\n'),
        ('                elif op == "setcc":\n', '''                elif op in ("shl_cl", "shr_cl"):
                    register = args[0]
                    # Capture both old operands before writing, including RCX aliases.
                    # REX.W D3 masks CL to six bits; Core's guard is separate.
                    old, count = regs[register], z.simplify(regs[1] & self.value(63))
                    result = old << count if op == "shl_cl" else z.LShR(old, count)
                    bit_index = self.value(64) - count if op == "shl_cl" else count - self.value(1)
                    shifted_out = (z.LShR(old, bit_index) & self.value(1)) != self.value(0)
                    # The unused CF expression at count zero has no observable effect.
                    state.flags = {"zf": z.simplify(z.If(count == 0, state.flags["zf"], result == 0)),
                                   "cf": z.simplify(z.If(count == 0, state.flags["cf"], shifted_out))}
                    regs[register] = z.simplify(result)
                elif op == "setcc":
'''),
    ]
    for old, new in changes:
        text = replace_once(text, old, new)
    return text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--installed-package", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    source, dest = args.installed_package.resolve(strict=True), args.destination.absolute()
    if dest.exists():
        raise ValueError("destination must not exist; partial attempts are retained")
    raw = {p.name: p.read_bytes() for p in source.glob("*.py")}
    before = {name: hashlib.sha256(data).hexdigest() for name, data in raw.items()}
    for name, digest in PINNED.items():
        if before[name] != digest:
            raise ValueError("reviewed installed source differs: " + name)
    package = dest / "hepta"
    package.mkdir(parents=True)
    # Source modules only: no credentials, config, runtime state or helper selection.
    for name, data in raw.items():
        (package / name).write_bytes(data)
    (dest / "patches").mkdir()
    changed = {}
    for name, transform in (("hia_safe_core.py", core_candidate),
                            ("hia_safe_core_x64.py", machine_candidate)):
        original = raw[name].decode()
        revised = transform(original)
        ast.parse(revised)
        (package / name).write_text(revised)
        patch = "".join(difflib.unified_diff(original.splitlines(True), revised.splitlines(True),
            fromfile="installed/" + name, tofile="isolated-research/" + name))
        (dest / "patches" / (name + ".patch")).write_text(patch)
        changed[name] = {"before": before[name], "after": hashlib.sha256(revised.encode()).hexdigest()}
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in source.glob("*.py")}
    if before != after:
        raise ValueError("installed source changed during snapshot")
    record = {"schema": "ce99.hia.checked-shifts.research-candidate.v1", "profile_version": VERSION,
              "production_profile_modified": False, "installed_package": str(source),
              "source_file_count": len(raw), "source_bytes": sum(map(len, raw.values())),
              "installed_sha256": before, "changed": changed, "candidate_source_root": str(package),
              "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "source_snapshot_consistent": True}
    (dest / "CANDIDATE_IDENTITY.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: record[k] for k in ("profile_version", "source_file_count", "source_bytes", "changed")}, sort_keys=True))


if __name__ == "__main__":
    main()

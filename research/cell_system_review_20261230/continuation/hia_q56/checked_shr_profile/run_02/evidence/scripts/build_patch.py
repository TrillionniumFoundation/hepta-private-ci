"""Create the review patch from exactly identified installed baseline sources."""

from __future__ import annotations

import argparse
import difflib
from hashlib import sha256
import json
from pathlib import Path


BASE = {
    "hia_safe_core.py": "fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78",
    "hia_safe_core_x64.py": "dc28de7fed8e351147e6d976f93faebb14ac105b585b81ee96094a907a0058d9",
}


def replace(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError("patch context is not unique: " + old[:80])
    return source.replace(old, new)


def core(source: str) -> str:
    source = replace(source, 'LEAF_ARTIFACT_PROFILE = ',
        'PROFILE_U64_SHR = "hia.safe-core.unsigned-acyclic-u64-shr.x86_64.research-v1"\n'
        'ARTIFACT_PROFILE_U64_SHR = "hia.safe-core.unsigned-acyclic-u64-shr.supplied-elf.x86_64.research-v1"\n'
        'LEAF_ARTIFACT_PROFILE = ')
    source = replace(source, 'OPERATIONS_V3 = OPERATIONS | WORD_MEMORY.keys()',
        'OPERATIONS_V3 = OPERATIONS | WORD_MEMORY.keys()\n'
        '# Research profile 4 is opt-in; old profile inventories stay unchanged.\n'
        'OPERATIONS_U64_SHR = OPERATIONS | {"int.shr.checked"}')
    source = replace(source,
        'require(type(profile_version) is int and profile_version in (1, 2, 3),\n'
        '            "Safe Core profile_version must be exactly 1, 2 or 3")',
        'require(type(profile_version) is int and profile_version in (1, 2, 3, 4),\n'
        '            "Safe Core profile_version must be exactly 1, 2, 3 or research 4")')
    source = replace(source,
        '3: (PROFILE_V3, ARTIFACT_PROFILE_V3, WIDTHS_V2)}[profile_version]',
        '3: (PROFILE_V3, ARTIFACT_PROFILE_V3, WIDTHS_V2),\n'
        '            4: (PROFILE_U64_SHR, ARTIFACT_PROFILE_U64_SHR, WIDTHS)}[profile_version]')
    source = replace(source,
        'require(op["op"] in (OPERATIONS_V3 if profile_version == 3 else OPERATIONS),',
        'require(op["op"] in (OPERATIONS_U64_SHR if profile_version == 4 else\n'
        '                                 OPERATIONS_V3 if profile_version == 3 else OPERATIONS),')
    source = replace(source,
        '                    "checked casts are outside Safe Core v1")\n'
        '            types.extend(p["type"] for p in op["out"])',
        '                    "checked casts are outside Safe Core v1")\n'
        '            if op["op"] == "int.shr.checked":\n'
        '                require(op["out"][0]["type"] == "u64",\n'
        '                        "research checked SHR requires exact u64 operands")\n'
        '            types.extend(p["type"] for p in op["out"])')
    source = replace(source,
        'def __init__(self, z, timeout_ms, *, widths=WIDTHS):\n        self.z, self.ctx = z, z.Context()',
        'def __init__(self, z, timeout_ms, *, widths=WIDTHS, u64_checked_shr=False):\n'
        '        require(type(u64_checked_shr) is bool, "explicit checked SHR model required")\n'
        '        self.u64_checked_shr = u64_checked_shr\n'
        '        self.z, self.ctx = z, z.Context()')
    source = replace(source,
        '                elif name == "int.mul.wrap":',
        '                elif name == "int.shr.checked":\n'
        '                    require(self.u64_checked_shr and typ == "u64",\n'
        '                            "checked SHR requires the explicit u64 research model")\n'
        '                    # Core checks the original count before any CPU masking.\n'
        '                    trap = z.UGE(args[1], self.bv(64))\n'
        '                    value = z.LShR(args[0], args[1])\n'
        '                elif name == "int.mul.wrap":')
    source = replace(source,
        't = _Theory(z, timeout_ms, widths=widths)',
        't = _Theory(z, timeout_ms, widths=widths, u64_checked_shr=profile_version == 4)')
    source = replace(source,
        'selfhost_u32_arithmetic_forms=hia_source_u32_calls)',
        'selfhost_u32_arithmetic_forms=hia_source_u32_calls,\n'
        '                       u64_checked_shr_forms=profile_version == 4)')
    return source


def decoder(source: str) -> str:
    source = replace(source,
        '\n           selfhost_u32_arithmetic_forms=False):',
        '\n           selfhost_u32_arithmetic_forms=False, u64_checked_shr_forms=False):')
    source = replace(source,
        '    result, pc = {}, 0',
        '    require(type(u64_checked_shr_forms) is bool, "explicit u64 SHR instruction profile required")\n'
        '    result, pc = {}, 0')
    source = replace(source,
        '        elif opcode == 0xc1:',
        '        elif u64_checked_shr_forms and opcode == 0xd3:\n'
        '            mode, reg, rm, disp, group = modrm()\n'
        '            require(wide and mode == 3 and high_r == 0 and group == 5,\n'
        '                    "only 64-bit register logical SHR by CL is admitted")\n'
        '            op, args = "shr_cl", (rm,)\n'
        '        elif opcode == 0xc1:')
    source = replace(source,
        '\n                 selfhost_u32_arithmetic_forms=False):',
        '\n                 selfhost_u32_arithmetic_forms=False, u64_checked_shr_forms=False):')
    source = replace(source,
        'selfhost_u32_arithmetic_forms=selfhost_u32_arithmetic_forms)',
        'selfhost_u32_arithmetic_forms=selfhost_u32_arithmetic_forms,\n'
        '                           u64_checked_shr_forms=u64_checked_shr_forms)')
    source = replace(source,
        '                elif op in ("shl", "shr"):',
        '                elif op == "shr_cl":\n'
        '                    register = args[0]\n'
        '                    # Read both old operands before writing, including RCX.\n'
        '                    old, count = regs[register], regs[1] & self.value(63)\n'
        '                    result = z.LShR(old, count)\n'
        '                    zero = count == 0\n'
        '                    state.flags = {\n'
        '                        "zf": z.If(zero, state.flags["zf"], result == 0),\n'
        '                        "cf": z.If(zero, state.flags["cf"],\n'
        '                                   (z.LShR(old, count - self.value(1)) & self.value(1)) != 0)}\n'
        '                    regs[register] = z.simplify(result)\n'
        '                elif op in ("shl", "shr"):')
    return source


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    patch, changed = [], {}
    for name, transform in (("hia_safe_core.py", core), ("hia_safe_core_x64.py", decoder)):
        raw = (args.baseline / name).read_bytes()
        if sha256(raw).hexdigest() != BASE[name]:
            raise ValueError("baseline identity mismatch: " + name)
        before = raw.decode()
        after = transform(before)
        compile(after, name, "exec")
        changed[name] = {"baseline_sha256": BASE[name], "candidate_sha256": sha256(after.encode()).hexdigest()}
        patch.extend(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
            fromfile="a/hepta/" + name, tofile="b/hepta/" + name))
    data = "".join(patch).encode()
    (here / "checked_shr_profile.patch").write_bytes(data)
    evidence = json.loads((here.parent / "mul" / "LOWERING_EVIDENCE.json").read_text())
    profile = {"schema": "hepta.hia.u64-checked-shr-research-profile.v1",
               "profile_version": 4,
               "artifact_profile": "hia.safe-core.unsigned-acyclic-u64-shr.supplied-elf.x86_64.research-v1",
               "installed_baseline": "/home/qian/hepta-hia-release-e8e4620c-270d-r3/hepta",
               "baseline_checker_sources": evidence["source_identity"],
               "changes": changed, "patch_sha256": sha256(data).hexdigest(),
               "solver_version": "4.15.4", "maximum_per_validation_timeout_ms": 60000,
               "old_profiles_unchanged": True, "installed_or_selected": False,
               "execution_authority_granted": False}
    (here / "PROFILE.json").write_text(json.dumps(profile, indent=2) + "\n")
    print(json.dumps({"patch_sha256": profile["patch_sha256"], "changes": changed}))


if __name__ == "__main__":
    main()

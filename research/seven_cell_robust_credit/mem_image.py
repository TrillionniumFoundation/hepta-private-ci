"""Build the pinned register from its original HIA source with the explicit byte ABI."""
import json
from pathlib import Path
import subprocess
import sys

from artifact_set import compiler_tree, COMPILER_TREE, layout
from replay import COMPILER, digest, read, same

REV = "cbae9bf26407225452148539dc1cacf6b4ceea1c"
SRC = "research/cell_biomimetic_20261221/continuation_v2/persistent_memory/cell_persistent_register_q24.hepta"
SOURCE = "9df23a852ad0cb081a8cadf2715e98cdee6f6932c098ec00e8412e5288694517"
LIB = "508781d3dd892742fe79e1890b3615e3b58ed4e849cf283d48802ec2c451bee7"
OBJECT = "bb185782af1f4d7e46e152cb55411b2145fec4fa0ed42ff97b615cf785e58667"
DRIVER = """
import json,sys
from pathlib import Path
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_program_native import build_program_machine
p = assemble_program(Path(sys.argv[1]).read_bytes())
r = build_program_machine(p,Path(sys.argv[2]),kind='object',foreign_buffer_exports=(('f0',88),))
print(json.dumps(r))
"""


def build(compiler, repo, work):
    work.mkdir(mode=0o700)
    count = compiler_tree(compiler)
    source = work / Path(SRC).name
    obj, lib = work / "register.o", work / "register.so"
    source.write_bytes(subprocess.check_output(["git", "show", REV+":"+SRC], cwd=repo))
    same(digest(source), SOURCE, "original register")
    def tool(*args):
        return json.loads(subprocess.check_output([sys.executable, "-B", "-E", "-s", *args], cwd=compiler))
    asm = tool("-m", "hepta", "check-assembly", source)
    core = tool("-m", "hepta", "verify", source)
    same([asm["accepted"],core["ok"],core["status"]], [True,True,"standalone_core_checked"], "verify")
    same(asm["source_sha256"], SOURCE, "assembly input")
    same(asm["core_sha256"], core["program_sha256"], "standalone core")
    built = tool("-c", DRIVER, source, obj)
    same(built["core_sha256"], core["program_sha256"], "lowered core")
    same(built["foreign_buffer_exports"], [["f0",88]], "explicit byte ABI")
    same(built["exports"], ["f0"], "only f0")
    flags = built["claims"]
    same([flags[k] for k in ("standalone_core_reverified","direct_machine_code","fallback_used",
                              "foreign_buffer_entrypoints_exposed")], [True,True,False,True], "direct emission")
    same(digest(obj), OBJECT, "object")
    same(built["object_sha256"], OBJECT, "build receipt")
    subprocess.run(["ld","-m","elf_x86_64","-shared","-z","defs","-z","noexecstack","-z","relro",
                    "-z","now","--build-id=none",obj,"-lc","-o",lib], check=True)
    same(digest(lib), LIB, "linked image")
    register = dict(elf=LIB, elf_bytes=lib.stat().st_size, **layout(lib, ["f0"]))
    same(register["text_bytes"], built["machine_text_bytes"], "linked length")
    temporal = read("schedule_lock.json")["artifacts"]["temporal"]
    report = dict(compiler=COMPILER, tree=COMPILER_TREE, files=count, source_commit=REV,
                  source_path=SRC, source=SOURCE, core=built["core_sha256"], object=OBJECT,
                  implementation=built["implementation_sha256"], profile=built["profile"],
                  machine=built["machine_text_sha256"], max_extent=88, register=register,
                  temporal=temporal, self_hosted=flags["self_hosted"], production=False)
    same(digest(source),SOURCE,"unchanged source")
    (work/"pair_lock.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    return report


if __name__ == "__main__":
    report = build(*(Path(p).resolve() for p in sys.argv[1:]))
    print(report["register"])

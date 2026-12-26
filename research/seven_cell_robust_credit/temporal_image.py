"""Build the repository's borrowed Q24 credit module with only f0 externally callable."""
import json
from pathlib import Path
import subprocess
import sys

from artifact_set import COMPILER,COMPILER_TREE,compiler_tree,layout
from mem_image import DRIVER
from replay import same,digest,HERE

SOURCE="389c41cea43b19fec5c21b5a16d0f1a728a29aaeaa2700fae2eb551bd051d4af"
CONTRACT="e113e73d8e5837538db5729b0da997626b934e4ed20fc30280cfb66bde0475e0"
OBJECT="38596263a33c9308f6a4ce9f5604c36d5090dc2ce534b8f13e50d39bb9774ea2"
IMAGE="40d0af908a4173683f37d7d1ad6de42e36df6ce2619fd3a5950e6bc126198499"
CODE=HERE.parents[1]/"hia"/"neuron_temporal_credit.hepta"
RULES=CODE.with_suffix(".contract.json")


def build(compiler,folder):
    folder.mkdir(mode=0o700)
    count=compiler_tree(compiler)
    same([digest(CODE),digest(RULES)],[SOURCE,CONTRACT],"repository module")
    def tool(*args):
        return json.loads(subprocess.check_output([sys.executable,"-B","-E","-s",*args],cwd=compiler))
    obj,lib=folder/"credit.o",folder/"temporal_credit.so"
    assembled=tool("-m","hepta","check-assembly",CODE)
    checked=tool("-m","hepta","verify",CODE)
    same([assembled["accepted"],checked["ok"],checked["status"]],[True,True,"standalone_core_checked"],"verification")
    same(assembled["core_schema"],"hepta.hia.program.v9","dialect")
    same(assembled["source_sha256"],SOURCE,"source")
    driver=DRIVER.replace("('f0',88)","('f0',1048576)")
    result=tool("-c",driver,CODE,obj)
    same(result["foreign_buffer_exports"],[["f0",1048576]],"buffer limits")
    same([checked["program_sha256"],result["core_sha256"]],[assembled["core_sha256"]]*2,"Core")
    flags=result["claims"]
    same([flags[k] for k in ("standalone_core_reverified","direct_machine_code","fallback_used",
                             "foreign_buffer_entrypoints_exposed")],[True,True,False,True],"direct emission")
    same([digest(obj),result["object_sha256"]],[OBJECT,OBJECT],"object")
    spec=folder/"interface.map"
    spec.write_bytes(b"{ global: f0; local: *; };\n")
    subprocess.run(["ld","-m","elf_x86_64","-shared","-z","defs","-z","noexecstack","-z","relro",
                    "-z","now","--build-id=none","--version-script=interface.map","credit.o","-lc","-o",lib.name],
                   cwd=folder,check=True)
    same(digest(lib),IMAGE,"private exports")
    info=layout(lib,["f0"])
    same(info["text_bytes"],result["machine_text_bytes"],"mapped extent")
    return dict(compiler=COMPILER,tree=COMPILER_TREE,files=count,library="temporal_credit",abi="three-borrowed-buffers",
                source=SOURCE,contract=CONTRACT,core=result["core_sha256"],assembly=assembled["core_schema"],
                profile=result["profile"],object=OBJECT,link_map=digest(spec),public_symbols_before=len(result["exports"]),
                access=["read","write","write"],extents=[1048576,1048576,0],
                entry=dict(elf=IMAGE,elf_bytes=lib.stat().st_size,**info),production=False,authority=False)


if __name__=="__main__":
    print(json.dumps(build(*[Path(x).resolve() for x in sys.argv[1:]]),sort_keys=True,indent=2))

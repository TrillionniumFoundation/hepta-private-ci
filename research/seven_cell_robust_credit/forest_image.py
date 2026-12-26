"""Build the HIA V9 paired gain forest from the reviewed, fixed source."""
import json
from pathlib import Path
import subprocess
import sys
from artifact_set import COMPILER,COMPILER_TREE,compiler_tree,layout
from mem_image import DRIVER
from replay import HERE,same,digest

CODE=HERE/"forest_cells.hepta"
SOURCE="90262cb0182e502e55aabe4fd97b835880cca6bb17d592547020b0254217f2b7"
CORE="fc16385fe0e446bb1a76fe90e8b65ad931bc2da35062afda2a499b01dfded95c"


def build(compiler,folder):
    folder.mkdir(mode=0o700)
    count=compiler_tree(compiler)
    same(digest(CODE),SOURCE,"source pin")
    def tool(*args):
        return json.loads(subprocess.check_output([sys.executable,"-B","-E","-s",*args],cwd=compiler))
    obj,lib=folder/"forest.o",folder/"forest.so"
    assembled=tool("-m","hepta","check-assembly",CODE)
    checked=tool("-m","hepta","verify",CODE)
    same([assembled["accepted"],checked["ok"],checked["status"]],[True,True,"standalone_core_checked"],"verification")
    same(assembled["core_schema"],"hepta.hia.program.v9","dialect")
    same(assembled["source_sha256"],SOURCE,"source")
    driver=DRIVER.replace("('f0',88)","('f0',46416)")
    result=tool("-c",driver,CODE,obj)
    same(result["foreign_buffer_exports"],[["f0",46416]],"buffer limits")
    same([checked["program_sha256"],result["core_sha256"],assembled["core_sha256"]],[CORE]*3,"Core")
    flags=result["claims"]
    same([flags[k] for k in ("standalone_core_reverified","direct_machine_code","fallback_used",
                             "foreign_buffer_entrypoints_exposed")],[True,True,False,True],"direct emission")
    same(digest(obj),result["object_sha256"],"object")
    same(result["exports"],["f0"],"only entry")
    subprocess.run(["ld","-m","elf_x86_64","-shared","-z","defs","-z","noexecstack","-z","relro",
                    "-z","now","--build-id=none","forest.o","-lc","-o",lib.name],cwd=folder,check=True)
    info=layout(lib,["f0"])
    same(info["text_bytes"],result["machine_text_bytes"],"mapped extent")
    return dict(compiler=COMPILER,tree=COMPILER_TREE,files=count,library="forest",abi="three-borrowed-buffers",
                source=SOURCE,core=CORE,assembly=assembled["core_schema"],profile=result["profile"],object=digest(obj),
                access=["read","write","write"],extents=[46416,24,120],
                entry=dict(elf=digest(lib),elf_bytes=lib.stat().st_size,**info),production=False,authority=False)


if __name__=="__main__":
    print(json.dumps(build(*[Path(x).resolve() for x in sys.argv[1:]]),sort_keys=True,indent=2))

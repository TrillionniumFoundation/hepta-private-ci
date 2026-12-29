"""Build the augmented matrix solver twice with the frozen HIA word compiler."""
from pathlib import Path
import json
import sys
from fp_bootstrap import compile_bytes, pinned, check, digest
from fp_compile import emit

HERE=Path(__file__).resolve().parent
IMAGE="ce02a6cea9b75a49e514d4c873e870dec738a42deca545613f85c71f4d976a8a"
BOOT="79157cde2eb956f365f1be1a7e42e89bda306510fd16410b04ee34627a12e444"


def main(root,seed,folder,dest):
    pinned(root,seed)
    sys.path.insert(0,str(root))
    exe=folder/"compiler2"
    seal=folder/"word_receipt.json"
    check(digest(seal)==BOOT and digest(exe)==IMAGE and
          json.loads(seal.read_bytes())["images"]==[IMAGE]*3,"compiler")
    source=(HERE/"solve.hepta").read_bytes()
    stock=compile_bytes(seed,source)
    check(stock.returncode!=0 and not stock.stdout,"unmodified seed")
    dest.mkdir(mode=0o700)
    a,b=[emit(exe,source,dest/str(i)) for i in (1,2)]
    check(a==b and a["instructions"]=={"divsd":1,"mulsd":1,"subsd":1},"compile")
    pinned(root,seed)
    receipt=dict(compiler=IMAGE,bootstrap=BOOT,program=a,stock_exit=stock.returncode,replicates=2,
                 builder=digest(HERE/"build_head.py"),active=False)
    out=dest/"native_build.json"
    out.write_text(json.dumps(receipt,sort_keys=True,separators=(",",":"))+"\n")


if __name__=="__main__":
    main(*(Path(p).resolve() for p in sys.argv[1:]))

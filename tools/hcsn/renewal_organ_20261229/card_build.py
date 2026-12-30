"""Add a bilingual draft codec to the verified fixed numerical kit."""
import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED

ROOT=Path(__file__).resolve().parent
SOURCE="06aa8ef90553d1db5124166fae1f9a1336b84f9ae6319585d041480996caab31"


def build(original,out):
    if sha256(original.read_bytes()).hexdigest()!=SOURCE:
        raise ValueError("rebuild the fixed edge archive")
    with ZipFile(original) as z:
        data={n:z.read(n) for n in z.namelist() if n!="SHA256SUMS"}
    for name in ("card_field.py","card_store.py","card_run.py","card_desk.py","edge_integer.py","card_registry.py"):
        data[name]=(ROOT/name).read_bytes()
    data["SHA256SUMS"]="".join(sha256(data[k]).hexdigest()+"  "+k+"\n" for k in sorted(data)).encode()
    with ZipFile(out,"x") as z:
        for name in sorted(data):
            info=ZipInfo(name,(2026,12,29,0,0,0))
            info.compress_type=ZIP_DEFLATED
            z.writestr(info,data[name],compresslevel=9)
    print(sha256(out.read_bytes()).hexdigest(),out.stat().st_size)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("fixed",type=Path)
    parser.add_argument("output",type=Path)
    a=parser.parse_args()
    build(a.fixed,a.output)

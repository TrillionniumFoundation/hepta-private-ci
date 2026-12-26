"""Measure one branch-parameter boundary of the pinned compiler."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

from native_head import compile_head
from planes_fixture import fixture
from planes_read import check
from planes_rows import rows


def run(hia,compiler):
    result = {}
    for k in range(4):
        with TemporaryDirectory() as work:
            d = Path(work)
            fixture(d)
            code,_ = rows(d/"original.json",d/"original.npz")
            call = "next(buf,dst,lane,"
            label = "next(ni:readbuf,no:mutbuf,nj:usize,"
            source = code.decode()
            check(source.count(call)==source.count(label)==1, "fixture")
            extended = source.replace(call,call+"j,"*k).replace(
                label,label+"".join(f"unused{j}:usize," for j in range(k))).encode()
            try:
                model,meta = compile_head(hia,compiler,d,64,generator=lambda _:extended)
            except ValueError as exc:
                if str(exc)!="compiler refused: 2":
                    raise
                result[k+15] = dict(compiler_status=2)
            else:
                check(model.call(bytes(6),1)==(0,bytes([4])),"entry")
                result[k+15] = dict(compiler_status=0,artifact=meta["artifact"])
    return result


if __name__ == "__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))

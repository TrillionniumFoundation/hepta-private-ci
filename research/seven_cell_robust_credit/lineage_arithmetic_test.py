"""Check source, manifest, program identity and the loaded arithmetic against integers."""
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from lineage_arithmetic import load
from lineage_hia import boundary
from lineage_source import check,wire


def main(src):
    handles,rate,loss=load(src)
    check(len(handles)==2)
    summary=boundary(rate,loss)
    failures=[]
    for name in ("manifest.json","linratio.so","linloss.so"):
        with TemporaryDirectory() as temp:
            dst=Path(temp)
            for n in ("manifest.json","linratio.so","linloss.so"):
                shutil.copyfile(src/n,dst/n)
            with (dst/name).open("ab") as f:
                f.write(b" ")
            try:
                load(dst)
            except ValueError:
                failures.append(name)
    check(len(failures)==3)
    return dict(results=summary,changes_rejected=failures)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main(Path(sys.argv[1]))))

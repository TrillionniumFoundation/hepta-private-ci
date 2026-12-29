"""Read only the packed evidence, without the original Rust tree, executable or test bytes."""
from pathlib import Path
import json
import runpy
import shutil
import tempfile
import sys

P = Path(__file__).resolve().parent
support = ["pre.py","driver.py","extend.py","plan.json","base.json","ordinary.json","upstream389.py",
           "upstream_plan.json","relaxation.rs","temporal_trace_anchored.rs","rate_reader.rs"]
trial = ["drive433.py","reference433.py","weighted433.rs","plan433.json"]


def main(receipt,source,reader,projection):
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp)
        for root,names in ((source,support),(reader,["weight_reader.rs"]),(P,trial)):
            for filename in names:
                shutil.copyfile(root/filename,dest/filename)
        return runpy.run_path(str(dest/"drive433.py"))["verify"](receipt,projection)


if __name__ == "__main__":
    paths = [P/"receipt433.json", P.parent/"typed_trace", P.parent/"work432", P.parent/"work427/inputs427.json"]
    if len(sys.argv)>1:
        paths = list(map(Path,sys.argv[1:]))
    print(json.dumps(main(*paths),sort_keys=True,indent=2))

"""Bind prior input bytes, the native receipt, and the independent arithmetic replay."""
from pathlib import Path
import gzip
import json
import runpy
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SUPPORT = ("pre.py", "driver.py", "extend.py", "plan.json", "base.json", "ordinary.json",
           "upstream389.py", "upstream_plan.json", "relaxation.rs", "temporal_trace_anchored.rs",
           "rate_reader.rs")
TRIAL = ("drive413.py", "assemble413.py", "projection413.json", "received413.rs",
         "native413.json", "packet413.gz")


def main(receiver, base, receipt):
    assembly = runpy.run_path(str(HERE/"assemble413.py"))
    packet, output, projection = assembly["assemble"](receiver, base)
    check = assembly["ck"]
    check(packet == gzip.decompress((HERE/"packet413.gz").read_bytes()), "all kernel input bytes")
    check(projection == json.loads((HERE/"projection413.json").read_bytes()), "binding and reference")
    check(assembly["stat"](output) == projection["reference5"]["bytes"], "output")
    with tempfile.TemporaryDirectory() as folder:
        temp = Path(folder)
        for root, names in [(base, SUPPORT), (HERE, TRIAL)]:
            for name in names:
                shutil.copyfile(root/name, temp/name)
        result = runpy.run_path(str(temp/"drive413.py"))["verify"](receipt)
    return result


if __name__ == "__main__":
    print(json.dumps(main(*map(Path, sys.argv[1:])), indent=2, sort_keys=True))

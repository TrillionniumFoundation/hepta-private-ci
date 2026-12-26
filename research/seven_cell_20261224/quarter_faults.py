"""Offline mutations on private copies. The native transport is never available to Rust here."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from exact_bridge import ensure
from exact_check import execute, inventory


def negative(exe,source,history,archive,root):
    initial = inventory(root)
    check = lambda path:execute("replay",exe,source,history,archive,path)
    baseline = check(root)
    ensure(baseline["rust"]["new_native_calls"]==0,"replay performed work")
    cases = [("parent.bin",0),("candidate.bin",1),("context.bin",30),("frame.bin",40),
             ("output.bin",112),("calls/prefix64/output.after.bin",16+112),
             ("calls/prefix64/input.before.bin",0),("calls/prefix64/RETURN.json",None),
             ("calls/prefix64/workspace.after.bin",0)]
    rejected = []
    with TemporaryDirectory(dir=root.parent) as tmp:
        tmp = Path(tmp)
        for i,(key,pos) in enumerate(cases):
            work = tmp/str(i)
            work.mkdir()
            # Only the retained comparison data varies. A new owner copy is verified each time.
            shutil.copytree(root/"qualification",work/"qualification")
            shutil.copytree(root/"owner",work/"owner")
            shutil.copyfile(root/"dispatch.once",work/"dispatch.once")
            file = work/"qualification"/key
            if pos is None:
                file.unlink()
            else:
                raw = bytearray(file.read_bytes())
                raw[pos] ^= 1
                file.write_bytes(raw)
            try:
                check(work)
            except (ValueError,FileNotFoundError,subprocess.CalledProcessError):
                rejected.append(key)
            else:
                raise AssertionError("different evidence passed")
    ensure(inventory(root)==initial and check(root)==baseline,"originals")
    return dict(rejected=rejected,new_native_calls=0,original_readback_equal=True)


if __name__=="__main__":
    print(json.dumps(negative(*(Path(arg).resolve() for arg in sys.argv[1:])),indent=2,sort_keys=True))

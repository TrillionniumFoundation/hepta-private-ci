"""Build and run the fixed Linux timing harness, without network or service access."""
import os
from pathlib import Path
import platform
import subprocess as sp
import sys

from room_data import check,digest,encode
from site_data import HERE,read,write


def run(folder,word,lag):
    root=folder.resolve()
    spec=read(root/"spec.json")
    code=HERE/"route_timer.c"
    exe=root/"timer"
    output=root/"actions.bin"
    check(not exe.exists() and not output.exists() and platform.machine()=="x86_64","new destination")
    flags=["-O3","-std=gnu11","-Wall","-Wextra","-Werror"]
    libraries=[]
    for path,group,name in [(word,"word","niche_word"),(lag,"lag","lag_code"),(lag,"lag","lag_shrink")]:
        lib=(path/(name+".so")).resolve()
        check(digest(lib.read_bytes())==read(HERE/(group+"_build.json"))["modules"][name]["shared_sha256"],
              "library")
        libraries.append(lib)
    sp.run(["cc",*flags,"-o",exe,code,*libraries],check=True)
    def verify():
        for key,pin in spec["files"].items():
            check(digest((root/(key+".bin")).read_bytes())==pin,"benchmark input")
    verify()
    affinity=os.sched_getaffinity(0)
    selected=min(affinity)
    os.sched_setaffinity(0,{selected})
    try:
        data=sp.check_output([exe],cwd=root)
    finally:
        os.sched_setaffinity(0,affinity)
    verify()
    buf=output.read_bytes()
    check(len(buf)==6*122388 and digest(buf)==spec["expected"],"every decision")
    arms=[buf[i*122388:(i+1)*122388] for i in range(6)]
    records=[list(map(int,line.split())) for line in data.splitlines()]
    check(len(records)==444 and all(len(r)==10 and sum(arms[r[2]])==r[-1] for r in records),"clock")
    result=dict(spec=spec,source=digest(code.read_bytes()),binary=digest(exe.read_bytes()),flags=flags,
                compiler=sp.check_output(["cc","--version"]).decode().splitlines()[0],cpu=selected,
                high=[sum(a) for a in arms],legs=records,output=digest(buf))
    write(root/"measured.json",result)
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*map(Path,sys.argv[1:]))))

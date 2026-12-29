"""Launch fresh interpreters for every batch under temporary local directories."""
import argparse
import ast
import json
from pathlib import Path
import runpy
import shutil
from subprocess import check_output
import sys
from tempfile import TemporaryDirectory

P=Path(__file__).resolve().parent
v=runpy.run_path(str(P/"client439.py"))
a=v["a"]
check=a["check"]


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,default=P.parent/"work419")
    p.add_argument("--registry",type=Path,default=P.parent/"work434"/"discovery434.py")
    args=p.parse_args()
    source,registry=args.source.resolve(),args.registry.resolve()
    cmd=[sys.executable,"-ISBO"]
    args_for_relay=["--source",str(source),"--registry",str(registry)]
    for path in (P/"agent439.py",P/"client439.py",source/"stripe412.py",registry):
        ast.parse(path.read_bytes(),feature_version=(3,9))
    stripe=v["load_program"](source/"stripe412.py",a["CODEC"])
    inputs=json.loads((source/"inputs419.json").read_bytes())
    index=a["unpack"](inputs["index"])
    r=stripe["Receiver"](index,a["ROOT"].hex())
    for group in inputs["steps"]:
        for q,resp in group.values():
            r.accept(a["unpack"](resp),a["unpack"](q))
    _,parts=stripe["pack"](r.full(),"parallel")
    with TemporaryDirectory() as base:
        d=Path(base)
        receipts=d/"relay"
        receipts.mkdir()
        for peer,role in a["ROLES"].items():
            node=d/str(peer)
            node.mkdir()
            for filename in (P/"agent439.py",source/"stripe412.py",registry):
                shutil.copyfile(filename,node/filename.name)
            if peer!=15:
                a["create"](node/"index.bin",index)
                a["create"](node/(role+".pkg"),parts[role])
        unchanged=0
        for wave in range(1,8):
            jobs=json.loads(check_output(cmd+[str(P/"client439.py"),"plan",str(wave),str(receipts)]+args_for_relay))
            check(set(map(int,jobs))==set(a["WAVES"][wave]),"relay wave")
            for key,job in jobs.items():
                node=d/key
                body=a["linear"](job)
                a["create"](node/("in%d.json"%wave),body)
                if key=="15" and wave==5:
                    check(len(list(node.iterdir()))==4,"empty replacement")
                endpoint=cmd+["agent439.py",key,str(wave)]
                answer=check_output(endpoint,input=body,cwd=node)
                check(len(answer.splitlines())==1 and len(answer)<8000,"size")
                before={x.name:(x.stat().st_mtime_ns,x.read_bytes()) for x in node.iterdir()}
                second=check_output(endpoint,input=body,cwd=node)
                check(second==answer and before=={x.name:(x.stat().st_mtime_ns,x.read_bytes())
                      for x in node.iterdir()},"identical read with no mutation")
                unchanged+=1
                a["create"](receipts/("%d-%s.json"%(wave,key)),answer)
        check((d/"15"/"B.pkg").read_bytes()==parts["B"],"exact repaired package")
        result=json.loads(check_output(cmd+[str(P/"client439.py"),"verify",str(receipts)]+args_for_relay))
        check(len(result["receipts"])==unchanged==14,"all jobs")
        print(json.dumps(dict(scope="local rehearsal only",identical_repeats=unchanged,verification=result),
                         indent=2,sort_keys=True))


if __name__=="__main__":
    main()

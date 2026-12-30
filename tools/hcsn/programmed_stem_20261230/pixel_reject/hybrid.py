"""Change only three otherwise correctly recognized keys in the failed rotation test."""
import json
from pathlib import Path
import subprocess
import tempfile
import study


def main():
    root=study.HERE
    lock=(root/"FROZEN.json").read_bytes()
    source=json.loads((root/"RESULTS.json").read_bytes())
    assert source["lock_sha256"]==study.digest(lock) and study.hashes()==json.loads(lock)
    data,_,_=study.packet()
    assert study.digest(data)==source["packet_sha256"]
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        cwd=Path(tmp)
        study.build(cwd)
        java=study.old.JAVA
        subprocess.run(java+["-m","jdk.compiler/com.sun.tools.javac.Main","-proc:none",
                       "-source","8","-target","8","-Xlint:all,-options","-classpath",str(cwd),
                       "-d",str(cwd),str(root/"Cases.java"),str(root/"Hybrid.java")],
                       check=True,cwd=cwd)
        text=subprocess.check_output(java+["-cp",str(cwd),"lab.hepta.eye.Hybrid"],cwd=cwd,
                                     input=data).decode("ascii")
    result={}
    for line in text.splitlines():
        kind,arm,goal,actions,stats=line.split("\t")
        v=json.loads(stats)
        result.setdefault(kind,{}).setdefault(arm,{})[goal]=[actions,v[0],v[1],v[9],v[8]]
    assert sum(len(v) for group in result.values() for v in group.values())==48
    print(json.dumps(result,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main()

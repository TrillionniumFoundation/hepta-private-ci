"""Re-run 64 cases after freeze to extract the independent environment action trace."""
import json
from pathlib import Path
import subprocess
import tempfile
import study


def main():
    lock=(study.HERE/"FROZEN.json").read_bytes()
    source=json.loads((study.HERE/"RESULTS.json").read_bytes())
    assert source["lock_sha256"]==study.digest(lock)
    assert study.hashes()==json.loads(lock)
    data,names,_=study.packet()
    assert study.digest(data)==source["packet_sha256"]
    with tempfile.TemporaryDirectory(dir=study.HERE) as tmp:
        root=Path(tmp)
        study.build(root)
        java=study.old.JAVA
        subprocess.run(java+["-m","jdk.compiler/com.sun.tools.javac.Main","-proc:none",
                       "-source","8","-target","8","-Xlint:all,-options","-classpath",str(root),
                       "-d",str(root),str(study.HERE/"Cases.java")],check=True,cwd=root)
        text=subprocess.check_output(java+["-cp",str(root),"lab.hepta.eye.Cases"],cwd=root,
                                     input=data).decode("ascii")
    failures={"rotate_FORCE":[],"slash1_PEN":[]}
    for line in text.splitlines():
        test,f,goal,actions,cells,foreign=line.split("\t")
        saved=actions[:4]
        assert saved!=goal
        entry=dict(font=names[int(f)],goal=goal,app_actions=actions,positions=cells,
                   foreign_presses=int(foreign),legal=int(saved[:2])<24 and int(saved[2:])<60)
        failures[list(failures)[int(test)]].append(entry)
    assert len(failures["rotate_FORCE"])==source["tasks"]["new"]["both_rotate"]["FORCE"][2]
    assert len(failures["slash1_PEN"])==source["tasks"]["new"]["slash1"]["PEN"][2]
    print(json.dumps(failures,sort_keys=True,indent=2))


if __name__=="__main__":
    main()

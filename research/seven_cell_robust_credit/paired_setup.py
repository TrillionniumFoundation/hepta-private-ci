"""Two fresh role-isolated ledgers and one pinned executable for both arms."""
import json
import os
from pathlib import Path
import subprocess
import sys

from catalog_controller import PUBLIC
from meter_suite import FILES,LOCK,PEER,check,patch,render,sha,write
from routed_restart import diagnostic

HERE = Path(__file__).resolve().parent
ARMS = ("double","single")
BUILD = "a2b051fce673a058920f5de874286c40d5628e04503a8e998be23b0da7e43aa9"
EXE = "learning_runtime-043126f0c137eb47"
GROUP = "pairedSplitA"


def controller():
    raw = diagnostic()
    check(sha(raw.encode())=="875aad493a1400068818c2e0295d5b0bba7686866555904f04e065bcc8b5d0db")
    for before,after,n in [
        ("routedSplit2",GROUP,2),
        ('"dec27CellHostA"/"build"/"signedcheck"/"deps"', '"dec27MixScope"/"peerBuild"',1),
        ('check(arm=="default")','check(arm in ("double","single"))',1),
        ('for arm in ("default",):','for arm in ("double","single"):',1),
        ('        check(execute(routes,y,"default"))',
         '        for arm in (("double","single") if y%2 else ("single","double")):\n'
         '            check(execute(routes,y,arm))',1),
    ]:
        check(raw.count(before)==n)
        raw = raw.replace(before,after)
    compile(raw,"paired_controller.py","exec")
    return raw


def install(here,dest):
    files = render(here)
    book = (here/"paired_build.json").read_bytes()
    check(sha(book)==BUILD)
    meta = json.loads(book)
    check(meta["lock"]==LOCK and meta["offline"] and meta["change"]["binary"]==EXE)
    check(meta["cli"]=="4900ae2de0aa36cb00985e756723c238d7f94c37c4f58a635b37af938f77dbfa")
    check(meta["run"]["summary"]=="417 passed, 13 skipped" and meta["adapter"]=="AgentdPanelLearningHostV1")
    files["meter_build.json"] = book.decode()
    patch(files,BUILD)
    for label in ("paired_commits.py","atomic_abstain.py"):
        code = (here/label).read_bytes()
        check(sha(code)==meta["instrument"][label])
        files[label] = code.decode()
    old = "    from settle_group import Group"
    new = "    from paired_commits import select\n    Group = select(root)"
    s = files["settle_observed.py"]
    check(s.count(old)==1)
    files["settle_observed.py"] = s.replace(old,new)
    s = files["fremont_evidence.py"]
    check(s.count(repr(FILES))==1)
    files["fremont_evidence.py"] = s.replace(repr(FILES),repr(FILES+("paired_commits.py","atomic_abstain.py")))
    dest.mkdir(mode=0o700)
    for p in here.iterdir():
        if p.suffix in (".py",".json",".hepta") and p.name not in files and p.is_file() and not p.is_symlink():
            write(dest/p.name,p.read_bytes())
    for k,text in files.items():
        if k.endswith(".py"):
            compile(text,k,"exec")
        write(dest/k,text.encode())
    return dict(build=BUILD,peer=PEER,group=sha(files["settle_observed.py"].encode()),
                provenance=sha(files["fremont_evidence.py"].encode()))


def setup(base,role):
    old = base/"meterTrial1"
    target = base/GROUP
    sensor = base/"sensorNative"
    check(role in ("AC","B") and base.is_absolute() and not target.exists())
    check(not (old/("B" if role=="AC" else "AC")).exists())
    ctl = controller()
    target.mkdir(mode=0o700)
    write(target/"paired_controller.py",ctl.encode())
    harness = target/"harness"
    result = install(HERE,harness)
    if role=="AC":
        binary = base/"dec27MixScope"/"peerBuild"/EXE
        check(sha(binary.read_bytes())==json.loads((HERE/"paired_build.json").read_bytes())["change"]["sha"])
        public = b"["+b",".join((old/"AC"/f"fremont{y}"/"public").read_bytes().strip()
                                for y in range(2013,2025))+b"]\n"
        check(sha(public)==PUBLIC)
    else:
        check(sha((old/"public_ids").read_bytes())==PUBLIC)
    for arm in ARMS:
        def peer(op,*args,data=b""):
            return subprocess.check_output([sys.executable,"-B","-S","meter_peer.py",op,
                                            target/arm,role,*args],cwd=harness,input=data).decode().strip()
        output = peer("install",old/"calendar",sensor)
        if role=="AC":
            check(output=="None")
            output = peer("attach",data=public)
        check(output==PUBLIC)
    return dict(**result,controller=sha(ctl.encode()),role=role,public=PUBLIC)


def read(base,arm,role,half):
    check(arm in ARMS and role in ("AC","B") and half in ("early","late"))
    target = base/GROUP
    harness = target/"harness"
    folder = target/arm
    check(sha((harness/"meter_peer.py").read_bytes())==PEER)
    check(sha((harness/"meter_build.json").read_bytes())==BUILD)
    first = 2013 if half=="early" else 2019
    data = subprocess.check_output([sys.executable,"-B","-S","meter_peer.py","export",
                                    folder,role,str(first),str(first+6)],cwd=harness)
    rows = json.loads(data)
    check([x["meter"]["year"] for x in rows]==list(range(first,first+6)))
    check(all(x["meter"]["role"]==role and x["meter"]["success"] for x in rows))
    return data


if __name__=="__main__":
    os.umask(0o077)
    action,*args = sys.argv[1:]
    if action=="controller":
        sys.stdout.write(controller())
    elif action=="setup":
        print(json.dumps(setup(Path(args[0]),args[1]),sort_keys=True))
    elif action=="export":
        sys.stdout.buffer.write(read(Path(args[0]),*args[1:]))
    else:
        raise ValueError("mode")

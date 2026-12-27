"""Prepare paired isolated hosts from each participant's own existing split."""
import json
import os
from pathlib import Path
import subprocess
import sys

from catalog_controller import PUBLIC
from meter_suite import LOCK,PEER,check,patch,render,sha,write

HERE = Path(__file__).resolve().parent


def install(here,dest,build):
    files = render(here)
    raw = (here/"meter_build.json").read_bytes()
    check(sha(raw)==build)
    book = json.loads(raw)
    original = json.loads(files["indexed_build.json"])
    previous = json.loads(files["settle_observed_build.json"])
    pins = {**original["source"],**previous["source"]}
    key = "tests/support/learning_cache.rs"
    pins["codex-rs/hepta-agentd/"+key] = book["bindings"][key]
    check(pins==book["source"] and book["lock"]==LOCK and book["offline"])
    check(book["change"]["profile"]==original["change"]["profile"])
    check(book["source_tree"]=="46e8cb4bc134ec4d48cf9175cd7e25f897934e43")
    check(book["change"]["sha"]=="516ec3a762fc2cd0986287caa987cb51c94cd5b001993f0c2f8076b98c43b0ed")
    check(book["cli"]=="4900ae2de0aa36cb00985e756723c238d7f94c37c4f58a635b37af938f77dbfa")
    check(book["adapter"]=="AgentdPanelLearningHostV1")
    patch(files,build)
    dest.mkdir(mode=0o700)
    for p in here.iterdir():
        if p.suffix in (".py",".json",".hepta") and p.name not in files and p.is_file() and not p.is_symlink():
            write(dest/p.name,p.read_bytes())
    for name,text in files.items():
        write(dest/name,text.encode())
    return dict(peer=PEER,build=build)


def controller():
    raw = (HERE/"catalog_controller.py").read_bytes()
    check(sha(raw)=="d2c32fc9b1e6e67513b711c4889546dbd90f3f141004c437fa04bef16786f0d3")
    s = raw.decode()
    for old,new,n in (
        ("catalogSplit1","routedSplit1",2),('"catalog-build"','"build"',1),
        ('for arm in ("default","off"):','for arm in ("default",):',1),
        ('for arm in (("default","off") if y%2 else ("off","default")):', 'for arm in ("default",):',1),
        ('check(arm in ("default","off"))','check(arm=="default")',1),
        ('    if arm=="off" and role=="AC":\n        command.append("HEPTA_TEST_CAPTURE_CATALOG=off")\n','',1),
        ("""            "expected='off' if Path(folder).name=='off' and role=='AC' else None\\n"
""","",1),
        ("get('HEPTA_TEST_CAPTURE_CATALOG')==expected","get('HEPTA_TEST_CAPTURE_CATALOG') is None",1),
        ('        for arm in ("default",):\n            check(execute(routes,y,arm))',
         '        check(execute(routes,y,"default"))',1)):
        check(s.count(old)==n)
        s = s.replace(old,new)
    compile(s,"routed_controller.py","exec")
    return s


def setup(work,old,sensor,role):
    check(role in ("B","AC") and work.is_absolute() and not work.exists())
    check(not (old/("B" if role=="AC" else "AC")).exists())
    ctl = controller()
    work.mkdir(mode=0o700)
    write(work/"routed_controller.py",ctl.encode())
    src = work/"sources"
    src.mkdir(mode=0o700)
    for f in HERE.iterdir():
        if f.suffix in (".py",".json",".hepta") and f.is_file() and not f.is_symlink():
            p = HERE/"routed_build.json" if f.name=="meter_build.json" else f
            (src/f.name).write_bytes(p.read_bytes())
    harness = work/"harness"
    digest = sha((src/"meter_build.json").read_bytes())
    info = install(src,harness,digest)
    if role=="AC":
        public = b"["+b",".join((old/"AC"/f"fremont{y}"/"public").read_bytes().strip()
                                for y in range(2013,2025))+b"]\n"
        check(sha(public)==PUBLIC)
    else:
        check(sha((old/"public_ids").read_bytes())==PUBLIC)
    for arm in ("default",):
        def peer(op,*args,data=b""):
            return subprocess.check_output([sys.executable,"-B","-S","meter_peer.py",op,
                                            work/arm,role,*args],cwd=harness,input=data).decode().strip()
        output = peer("install",old/"calendar",sensor)
        if role=="AC":
            check(output=="None")
            output = peer("attach",data=public)
        check(output==PUBLIC)
    return dict(controller=sha(ctl.encode()),role=role,peer=info["peer"],build=info["build"],public=PUBLIC)


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1:]==["controller"]:
        sys.stdout.write(controller())
        raise SystemExit(0)
    print(json.dumps(setup(*map(Path,sys.argv[1:4]),sys.argv[4]),sort_keys=True))

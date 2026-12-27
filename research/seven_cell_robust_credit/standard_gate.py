"""Reconcile an exact GitHub standard gate with the signed Cell run."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ARCHIVE = "b94a338e1cfb45dc68de2a0fb67e36fece3162f72ec4d93d4300cf75a8be167b"
SIGNED = "872e2ba46054a1bb16c5161ac213467579e8a903"
BASE = "9f1ae4287ce04762858634d5551618aa94c6cfb4"
CONTROL = "03adb4ae07752570ce52037095fd2c47bd6ed9d4"
PATCH = "3bbfb27ed2617242f9e89b468f1a9a12e11c1aeaa1c533067aa2117dd9e0781c"
NAME = ("codex-hepta-agentd::supervisord_product_e2e",
        "five_real_agents_survive_daemon_restart_and_isolate_one_agent_release_changes")


def check(condition):
    if not condition:
        raise ValueError("inconsistent standard gate evidence")


def digest(raw):
    return sha256(raw).hexdigest()


def packed(rows):
    return (json.dumps(rows, ensure_ascii=True, separators=(",", ":"), sort_keys=True)+"\n").encode()


def results(raw):
    return sorted(tuple(line.split()[-2:]) for line in raw.decode(errors="replace").splitlines()
                  if re.match(r"^ *PASS ", line))


def inspect_archive(raw):
    check(len(raw)==262701 and digest(raw)==ARCHIVE)
    with ZipFile(BytesIO(raw)) as z:
        check(len(z.infolist())==len(set(z.namelist()))==56)
        report=json.loads(z.read("RESULT.json"))
        check(report["base_commit"]==BASE and report["control_commit"]==CONTROL)
        check(report["final_patch_sha256"]==report["patch_sha256"]==PATCH)
        check(report["protected_unchanged"] is True and report["status"]=="failed")
        junit=z.read("test-0.junit.xml")
        log=z.read("test.stderr.log")
        plain=re.sub(rb"\x1b\[[0-9;]*[a-zA-Z]", b"", log)
        check(b"331 tests run: 330 passed, 1 failed, 6 skipped" in plain)
        cases=list(ElementTree.fromstring(junit).iter("testcase"))
        def name(c):
            return c.attrib["classname"],c.attrib["name"]
        tests=sorted(map(name,cases))
        check(len(set(tests))==len(cases)==331)
        passed=results(plain)
        check(len(passed)==330 and set(tests)==set(passed)|{NAME})
        failed=[case for case in cases if case.find("failure") is not None]
        check(len(failed)==1 and name(failed[0])==NAME)
        err=failed[0].findtext("system-err","").splitlines()[0]
        earlier,later=err.split("direct_endpoint=",1)
        check("after peer stop/restart" in earlier)
        check("lifecycle: Running, lifecycle_generation: 6, active: true, healthy: false" in earlier)
        check("spawn_generation: Some(5), runtime_generation: Some(6)" in earlier)
        check("promotion_ready: true, ready: true, fenced: false, lifecycle: Running" in later)
        check("snapshot_pid_matches=true" in later)
        pid=re.search(r"process_id: Some\((\d+)\)",earlier)
        check(pid is not None and re.search(r"process_id: (\d+)",later).group(1)==pid.group(1))
        paths={n.split("/",1)[1]:digest(z.read(n)) for n in z.namelist()
               if n.startswith("final-source/") and n.endswith(".rs")}
        check(len(paths)==17 and all(re.fullmatch(r"codex-rs/hepta-agentd/src/[a-z_]+\.rs",n)
                                     for n in paths))
    return dict(paths=paths,tests=tests),dict(archive=ARCHIVE,junit=digest(junit),log=digest(log),
        control=CONTROL,base=BASE,patch=PATCH,run=52124931418,job=161178170618,artifact=17999448875,
        passed=330,failed=1,skipped=6,test=NAME,same_pid=True,spawn=5,runtime=6,
        snapshot_healthy=False,subsequent_direct_ready=True)

def compare(items, raw, signed, source):
    expected=signed["logs"]["signed21Full"]
    check(digest(raw)==expected["sha256"] and len(raw)==expected["bytes"])
    passed=results(raw)
    check(len(passed)==len(set(passed))==expected["count"]==462)
    check(digest(packed(passed).rstrip(b"\n"))==expected["test_sha256"])
    old=set(map(tuple,items["tests"]))
    check(len(old)==331 and old<=set(passed))
    changed=sorted(n for n,pin in items["paths"].items() if digest(source(n))!=pin)
    check(len(changed)==10)
    return dict(signed=SIGNED,source=signed["candidate"],previous_cases=len(old),
                count=len(passed),other_cases=len(passed)-len(old),
                passed_including_failed_case=NAME in passed,source_files=len(items["paths"]),
                different=changed,log=digest(raw))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("zip",type=Path)
    parser.add_argument("--signed-log",type=Path)
    opts=parser.parse_args()
    items,facts=inspect_archive(opts.zip.read_bytes())
    report=json.loads((HERE/"standard_gate.json").read_bytes())
    check(packed(facts)==packed(report["actions"]))
    check(digest(packed(items))==report["index_sha256"])
    if opts.signed_log:
        def git(*args):
            return subprocess.check_output(["git",*args],cwd=HERE)
        signed=json.loads((HERE/"signed_run.json").read_bytes())
        check(git("rev-parse",SIGNED+":codex-rs").decode().strip()==signed["candidate"])
        row=compare(items,opts.signed_log.read_bytes(),signed,lambda n:git("show",SIGNED+":"+n))
        check(row==report["comparison"])
    print("verified",facts["run"],"remote failure",NAME[-1],
          "compared local log" if opts.signed_log else "archive only")


if __name__=="__main__":
    main()

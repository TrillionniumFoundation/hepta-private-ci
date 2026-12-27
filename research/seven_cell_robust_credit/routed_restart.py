"""Regenerate a fresh full run after a failed rendezvous, without reusing a panel."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from routed_setup import check,controller,setup,write


def diagnostic():
    source = controller()
    check(sha256(source.encode()).hexdigest()=="7e3c7827422853e526ed68376ea607267bfeb18347d74e3f60ded59bf545f539")
    def replace(a,b,n=1):
        nonlocal source
        check(source.count(a)==n)
        source = source.replace(a,b)
    replace("routedSplit1","routedSplit2",2)
    replace("from contextlib import ExitStack","from contextlib import ExitStack\nfrom tempfile import TemporaryFile")
    replace("    check(read(b)==[\"ready\",\"B\",mode] and read(a)==[\"ready\",\"AC\",mode])",
            '''    row["phase"] = "wait_B"
    check(read(b)==["ready","B",mode])
    row["phase"] = "wait_AC"
    check(read(a)==["ready","AC",mode])
    row["phase"] = "running"''')
    replace("            peers = {}","            peers,errors = {},{}")
    replace("                    peers[role] = stack.enter_context(subprocess.Popen(",
            '''                    errors[role] = stack.enter_context(TemporaryFile())
                    peers[role] = stack.enter_context(subprocess.Popen(''')
    replace("stdout=subprocess.PIPE,stderr=subprocess.DEVNULL","stdout=subprocess.PIPE,stderr=errors[role]")
    replace('                result["complete"] = True','''                result["phase"] = "complete"
                result["complete"] = True''')
    replace("                            proc.terminate()",'''                            proc.terminate()
                if not result["complete"]:
                    result["diagnostic"] = {}
                    for role,fp in errors.items():
                        fp.seek(0)
                        raw = fp.read()
                        tags = ("timed out","broken pipe","connection reset","connection closed",
                                "failed to start","refused","traceback","memory","no route","disconnected")
                        result["diagnostic"][role] = dict(
                            size=len(raw),digest=sha256(raw).hexdigest(),
                            exit=peers[role].poll() if role in peers else None,
                            signals=[tag for tag in tags if tag.encode() in raw.lower()])''')
    compile(source,"restart_controller.py","exec")
    return source


def main(work,old,sensor,role):
    check(work.name=="routedSplit2")
    source = diagnostic()
    reply = setup(work,old,sensor,role)
    write(work/"restart_controller.py",source.encode())
    reply["diagnostic"] = sha256(source.encode()).hexdigest()
    return reply


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1:]==["controller"]:
        sys.stdout.write(diagnostic())
    else:
        print(json.dumps(main(*map(Path,sys.argv[1:4]),sys.argv[4]),sort_keys=True))

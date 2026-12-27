"""One dedicated stdio connection per year and host through an existing operator route."""
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys
from time import monotonic_ns as now

PEER = "924f8ec02d4e61b3a89941b51685a24bf855e742582a716a250f98733077842f"
PUBLIC = "45fc9c33f04bfd78acb74869c920a2133da5797e8c1f443ef8c1c3e9f076840d"
ROLES = ("B","AC")


def check(value):
    if not value:
        raise ValueError("relay invariant")


def wire(v):
    return (json.dumps(v,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")


def read(proc):
    raw = proc.stdout.readline(512)
    check(0<len(raw)<512)
    value = json.loads(raw)
    check(wire(value)==raw and type(value)==list)
    return value


def write(proc,v):
    data = wire(v)
    check(proc.stdin.write(data)==len(data))
    proc.stdin.flush()


def route(table,role,year,arm,probe=False):
    alias,folder = table[role]
    check(role in ROLES and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,48}",alias))
    base = Path(folder)
    check(base.is_absolute() and ".." not in base.parts and 2013<=year<=2024)
    check(arm in ("default","off"))
    run = base/"catalogSplit1"/arm
    lab = base/"catalogSplit1"/"harness"
    exe = base/"env"/"bin"/"python"
    cli = base/"dec27CellProfilesA"/"signedcheck"/"codex"
    binary = base/"dec27CellHostA"/"catalog-build"/"signedcheck"/"deps"/"learning_runtime-043126f0c137eb47"
    command = ["systemd-run","--user","--wait","--quiet","--collect","--pipe","--service-type=exec",
               "-p","CPUQuota=25%","-p","CPUQuotaPeriodSec=100ms","-p","MemoryMax=2G",
               "-p","MemorySwapMax=0","-p","TasksMax=256","--working-directory",str(lab)]
    if role=="AC":
        command += ["--setenv=HEPTA_COGNITIVE_TEST_CODEX_EXE="+str(cli)]
    command += ["/usr/bin/env","-u","HEPTA_TEST_CAPTURE_CATALOG"]
    if arm=="off" and role=="AC":
        command.append("HEPTA_TEST_CAPTURE_CATALOG=off")
    command += ["/usr/bin/taskset","--cpu-list","1",str(exe),"-B","-S"]
    if probe:
        code = (
            "from pathlib import Path\nfrom hashlib import sha256\nimport os,sys\n"
            "from meter_peer import limits,assigned,wire\n"
            "folder,role,peer,public=sys.argv[1:]\n"
            "expected='off' if Path(folder).name=='off' and role=='AC' else None\n"
            "assert os.environ.get('HEPTA_TEST_CAPTURE_CATALOG')==expected\n"
            "assert sha256(Path('meter_peer.py').read_bytes()).hexdigest()==peer\n"
            "assert os.sched_getaffinity(0)=={1} and limits()\n"
            "rows=[]\n"
            "for year in range(2013,2025):\n"
            " root=Path(folder)/role/f'fremont{year}'\n"
            " assigned(root,role)\n"
            " assert not any((root/f).exists() for f in ['started','observed','failure','meter'])\n"
            " rows.append((root/'public').read_bytes().strip())\n"
            "assert sha256(b'['+b','.join(rows)+b']\\n').hexdigest()==public\n"
            "print('ready')\n")
        command += ["-c",code,str(run),role,PEER,PUBLIC]
    else:
        command += ["meter_peer.py","trial",str(run),role,str(year)]
        if role=="AC":
            command.append(str(binary))
    return ["/usr/bin/ssh","-T","-x","-a","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
            "-o","ClearAllForwardings=yes","-o","ConnectTimeout=12",alias,shlex.join(command)]


def exchange(links,y,row):
    mode = "fremont"+str(y)
    a,b = links["AC"],links["B"]
    check(read(b)==["ready","B",mode] and read(a)==["ready","AC",mode])
    channel = sha256()
    row["ready"] = now()-row["start"]
    write(a,["begin",mode])
    for slot in range(8):
        for sent,received in (("outputs","scored"),("replayed","verified")):
            query = read(a)
            check(query[:3]==[sent,mode,slot])
            start = now()
            write(b,query)
            value = read(b)
            row["wait_ns"].append(now()-start)
            check(value[:3]==[received,mode,slot])
            channel.update(wire(query))
            channel.update(wire(value))
            row["channel"] = channel.hexdigest()
            write(a,value)
    check(read(a)==["done","AC",mode,row["channel"]])
    write(b,["close",mode])
    check(read(b)==["done","B",mode,row["channel"]])


def timeout(*_):
    raise TimeoutError("peer deadline")


def execute(table,y,arm):
    result = dict(year=y,arm=arm,wait_ns=[],channel=None,start=now(),complete=False)
    signal.alarm(360)
    try:
        with ExitStack() as stack:
            peers = {}
            try:
                for role in ROLES:
                    peers[role] = stack.enter_context(subprocess.Popen(
                        route(table,role,y,arm),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL))
                exchange(peers,y,result)
                for proc in peers.values():
                    check(proc.wait(timeout=30)==0 and proc.stdout.read(1)==b"")
                result["complete"] = True
            finally:
                signal.alarm(0)
                for proc in peers.values():
                    if proc.poll() is None:
                        proc.stdin.close()
                        try:
                            proc.wait(timeout=10)
                        except subprocess.TimeoutExpired:
                            proc.terminate()
    except (ValueError,TimeoutError,OSError,subprocess.SubprocessError) as err:
        result["failure"] = type(err).__name__
    result["runtime_ns"] = now()-result.pop("start")
    print(wire(result).decode().strip(),flush=True)
    return result["complete"]


def main():
    routes = json.load(sys.stdin)
    check(set(routes)==set(ROLES) and routes["B"][0]!=routes["AC"][0])
    action, = sys.argv[1:]
    if action=="check":
        for arm in ("default","off"):
            for role in ROLES:
                trial = subprocess.run(route(routes,role,2013,arm,True),stdin=subprocess.DEVNULL,
                                       capture_output=True,timeout=50)
                print(arm,role,trial.returncode,trial.stdout==b"ready\n",len(trial.stderr),flush=True)
                check(trial.returncode==0 and trial.stdout==b"ready\n")
        return
    check(action=="run")
    signal.signal(signal.SIGALRM,timeout)
    for y in range(2013,2025):
        for arm in (("default","off") if y%2 else ("off","default")):
            check(execute(routes,y,arm))


if __name__=="__main__":
    main()

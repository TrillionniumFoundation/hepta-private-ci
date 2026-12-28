"""Bridge one signed Agentd panel to the external observer. This process has no label file."""
from hashlib import sha256
from pathlib import Path
import json,os,resource,socket,subprocess,sys,tempfile,time
from xml.etree import ElementTree as ET
from lineage_source import check,wire

CASE="learning_fit::cache::calendar_refresh_with_external_questions"


def send(obj):
    sys.stdout.buffer.write(wire(obj))
    sys.stdout.buffer.flush()


def mark():
    child=resource.getrusage(resource.RUSAGE_CHILDREN)
    me=resource.getrusage(resource.RUSAGE_SELF)
    return [time.monotonic_ns(),round(1e6*(child.ru_utime+child.ru_stime)),round(1e6*(me.ru_utime+me.ru_stime))]


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


def panel(rs,env,folder,slot):
    start=mark()
    folder.mkdir()
    with tempfile.TemporaryDirectory(dir="/dev/shm",prefix="reg121-") as tmp,socket.socket(socket.AF_UNIX) as sock:
        addr=str(Path(tmp)/"peer")
        sock.bind(addr)
        sock.listen(1)
        sock.settimeout(1)
        run={k:v for k,v in env.items() if not k.startswith("HEPTA_TEST_CACHE_")}
        run.update(HEPTA_TEST_CACHE_DEFERRED="1",HEPTA_TEST_CACHE_OBSERVED="1",
                   HEPTA_TEST_CACHE_SOCKET=addr,HEPTA_TEST_CACHE_SLOT=str(slot))
        args=["just","test","-p","codex-hepta-agentd","--test","learning_runtime","--cargo-profile","ci-test",
              "--locked","--offline","--run-ignored","ignored-only","--test-threads","1","--retries","0",
              "--success-output","immediate",CASE]
        log=folder/"panel.txt"
        trace=folder/"events.jsonl"
        with log.open("xb") as out,trace.open("xb") as tape:
            with subprocess.Popen(args,cwd=rs,env=run,stdin=subprocess.DEVNULL,
                                  stdout=out,stderr=subprocess.STDOUT) as proc:
                while True:
                    try:
                        conn,_=sock.accept()
                        break
                    except socket.timeout:
                        check(proc.poll() is None)
                opened=mark()
                with conn,conn.makefile("rwb") as pipe:
                    conn.settimeout(65)
                    for _ in range(40):
                        line=pipe.readline(512)
                        if not line:
                            break
                        check(line.endswith(b"\n") and len(line)<512)
                        question=line[:-1].decode("ascii")
                        send(["ask",slot,question])
                        reply=sys.stdin.buffer.readline(2048)
                        check(reply.endswith(b"\n") and len(reply)<2048)
                        data=json.loads(reply)
                        check(wire(data)==reply and isinstance(data,list))
                        tape.write(wire([question,data]))
                        tape.flush()
                        pipe.write(reply)
                        pipe.flush()
                    else:
                        raise ValueError("excess exchange")
                closed=mark()
                check(proc.wait()==0)
        check(len(trace.read_bytes().splitlines())==30)
        xml=rs/"target/nextest/local/junit.xml"
        [case]=ET.parse(xml).findall(".//testcase")
        check(case.get("name")==CASE and case.get("classname")=="codex-hepta-agentd::learning_runtime")
        check(not any(v.tag in {"error","failure","skipped"} for v in case))
        with (folder/"panel.xml").open("xb") as f:
            f.write(xml.read_bytes())
        body=log.read_text()
        check(body.count(CASE+" ... ok")==3)
        evidence=dict(slot=slot,log=checksum(log),xml=checksum(xml),events=checksum(trace),
                      time=case.get("time"),clock=[start,opened,closed,mark()])
        with (folder/"cost.json").open("xb") as f:
            f.write(wire(evidence))
        send(["end",slot,evidence])

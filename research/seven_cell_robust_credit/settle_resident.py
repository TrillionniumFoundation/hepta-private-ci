"""One read-owner process per phase, one fresh connection per request. Same durable supply."""
from contextlib import ExitStack,contextmanager
import json
import os
from pathlib import Path
import socket
import subprocess
import sys

from cache_tasks import HERE,encoded,require
import settle_proxy
import settle_service
from settle_payer import initialise,supply
from settle_store import serve

THIS = HERE/"settle_resident.py"


def provider(folder,pin,address):
    count = 0
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(address)
        try:
            server.listen(4)
            server.settimeout(240)
            print("listening",flush=True)
            while True:
                client,_ = server.accept()
                with client,client.makefile("rwb") as stream:
                    client.settimeout(10)
                    raw = stream.readline(512)
                    command = json.loads(raw)
                    require(encoded(command)==raw and not stream.read(1),"input")
                    if command==[]:
                        stream.write(encoded(count))
                        stream.flush()
                        return
                    index,line = command
                    receipt = supply(folder,pin,index,line,"")
                    count += 1
                    try:
                        stream.write(encoded(receipt))
                        stream.flush()
                    except (BrokenPipeError,ConnectionResetError):
                        # The response was committed. The next connection starts a new request.
                        pass
        finally:
            os.unlink(address)


def query(address,message):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(20)
        client.connect(address)
        client.sendall(encoded(message))
        client.shutdown(socket.SHUT_WR)
        with client.makefile("rb") as inp:
            raw = inp.readline(512)
            data = json.loads(raw)
            require(encoded(data)==raw and not inp.read(1),"reply")
            return data


def read(address,pin,index,line):
    p,i,action,value,cached = query(address,[index,line])
    require([p,i,action]==[pin,index,line] and type(value)==int and type(cached)==bool,"identity")
    return value


@contextmanager
def launch(folder,pin,address):
    require(len(os.fsencode(address))<108,"socket length")
    with subprocess.Popen([sys.executable,"-B","-S",THIS,"provide",folder,pin,address],
                          stdout=subprocess.PIPE) as proc:
        try:
            require(proc.stdout.readline()==b"listening\n","reader")
            yield address
            n = query(address,[])
            require(proc.wait(timeout=15)==0 and not proc.stdout.read(1),"reader exit")
            with (folder/"invocations").open("xb") as out:
                out.write(encoded(n))
        finally:
            if proc.poll() is None:
                proc.terminate()


def broker(root,address,case):
    public = json.loads((root/"assignment").read_bytes())
    paths = {}
    class Scorer(settle_proxy.Scorer):
        def __init__(self,folder,pin):
            super().__init__(folder,pin)
            self.args = [sys.executable,"-B","-S",THIS,"score",folder,pin,paths[folder.name]]
    with ExitStack() as stack:
        for phase,pin in public["pins"].items():
            initialise(root/phase,pin)
            paths[phase] = stack.enter_context(launch(root/phase,pin,address+"."+phase))
        settle_proxy.serve(root,address,case,Scorer)


if __name__=="__main__":
    os.umask(0o077)
    command,*args = sys.argv[1:]
    if command=="score":
        folder,pin,address = Path(args[0]),args[1],args[2]
        serve(folder,pin,lambda i,line:read(address,pin,i,line))
    elif command=="provide":
        provider(Path(args[0]),*args[1:])
    elif command=="run":
        target,source,native,out = args
        binary = None if target=="fixture" else Path(target).resolve()
        result = settle_service.run(binary,Path(source),Path(native),Path(out),THIS)
        print(json.dumps(result,sort_keys=True,indent=2))
    else:
        broker(Path(command),*args)

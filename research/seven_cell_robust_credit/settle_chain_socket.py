"""One local request for five paid observations. Keep the provider independent of fitting."""
from contextlib import closing,contextmanager
import json
import os
from pathlib import Path
import socket
import subprocess
import sys

from cache_tasks import HERE,encoded,require
from settle_chain import Chain

THIS = HERE/"settle_chain_socket.py"


def provider(owner,address):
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
                    receipt = owner.panel(index,line)
                    count += len(receipt)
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
            raw = inp.readline(4096)
            data = json.loads(raw)
            require(encoded(data)==raw and not inp.read(1),"reply")
            return data


@contextmanager
def armed(folder,pin,address):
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


if __name__=="__main__":
    os.umask(0o077)
    require(sys.argv[1]=="provide","command")
    with closing(Chain(Path(sys.argv[2]),sys.argv[3])) as owner:
        provider(owner,sys.argv[4])
        require(owner.repairs==0,"normal run")

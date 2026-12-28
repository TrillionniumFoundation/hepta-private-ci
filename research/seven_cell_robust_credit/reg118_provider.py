"""Keep an offline llama.cpp instance on loopback for one opt-in read-only product test."""
from contextlib import contextmanager
from hashlib import sha256
import http.client
import json,os,re,shutil,socket,subprocess,tempfile,time
from pathlib import Path

MODEL="hepta-local-qwen2.5-0.5b"
FILE="qwen2.5-0.5b-instruct-q4_k_m.gguf"
PIN="74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"
BUILD="e10b23b71e6547d1cf670aad7e38aa66ea16a4593eb7b30a374adb119caf12a1"


def digest(path):
    h=sha256()
    with path.open("rb") as f:
        for buf in iter(lambda:f.read(1048576),b""):
            h.update(buf)
    return h.hexdigest()


def call_local(port,path,query=None):
    client=http.client.HTTPConnection("127.0.0.1",port,timeout=90 if query else 4)
    try:
        if query:
            client.request("POST",path,json.dumps(query),{"Content-Type":"application/json"})
        else:
            client.request("GET",path)
        r=client.getresponse()
        raw=r.read(1<<20)
        return r.status,json.loads(raw)
    finally:
        client.close()


@contextmanager
def live(folder,log):
    binary=Path(shutil.which("llama-server")).resolve()
    model=(folder/FILE).resolve()
    if digest(binary)!=BUILD or digest(model)!=PIN:
        raise ValueError("version")
    with socket.socket() as s:
        s.bind(("127.0.0.1",0))
        port=s.getsockname()[1]
    args=[str(binary),"--offline","--host","127.0.0.1","--port",str(port),
          "-m",str(model),"--alias",MODEL,"--ctx-size","16384","--parallel","1","--seed","118",
          "--temp","0","--threads","2","--threads-batch","2","--n-gpu-layers","0",
          "--no-mmproj","--no-webui","--no-ui-mcp-proxy","--log-colors","off"]
    with tempfile.TemporaryDirectory(dir=folder) as work,log.open("xb") as f:
        env=dict(HOME=work,PATH=os.environ["PATH"],TMPDIR=work,LC_ALL="C",OMP_NUM_THREADS="2")
        proc=subprocess.Popen(args,env=env,cwd=work,stdin=subprocess.DEVNULL,stdout=f,stderr=f)
        try:
            end=time.monotonic()+120
            while proc.poll() is None and time.monotonic()<end:
                try:
                    if call_local(port,"/health")[0]==200:
                        status,result=call_local(port,"/v1/models")
                        if status==200 and any(x["id"]==MODEL for x in result["data"]):
                            break
                except OSError:
                    pass
                time.sleep(.2)
            else:
                raise RuntimeError("local model unavailable")
            yield port
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=10)


def responses(log):
    # Only summarize the HTTP result and timing lines. Never retain request content.
    data=log.read_text(errors="replace")
    return dict(responses=re.findall(r"POST /v1/responses [^\n]*? ([1-5]\d\d)\b",data),
                timings=len(re.findall(r"total time\s*=",data)))

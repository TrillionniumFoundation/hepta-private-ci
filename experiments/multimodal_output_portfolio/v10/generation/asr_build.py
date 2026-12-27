"""Fetch a pinned public CPU reference ASR and build it in a new study directory."""
import os,hashlib,shutil,subprocess,tarfile
from urllib.request import urlopen
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

REV="a8d002cfd879315632a579e73f0148d06959de36"
MODEL="c78c86eb1a8faa21b369bcd33207cc90d64ae9df"
def save(url,path):
    if path.exists():
        return
    partial=path.with_suffix(".part")
    with urlopen(url,timeout=75) as stream,partial.open("wb") as f:
        shutil.copyfileobj(stream,f)
    partial.replace(path)


def weights():
    save("https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.en.bin",Path("tiny.en.bin"))
    assert hashlib.sha1(Path("tiny.en.bin").read_bytes()).hexdigest()==MODEL
    print("model",MODEL,flush=True)


def build():
    archive=Path("source.tar.gz")
    save("https://codeload.github.com/ggml-org/whisper.cpp/tar.gz/"+REV,archive)
    print("source",hashlib.sha256(archive.read_bytes()).hexdigest(),flush=True)
    with tarfile.open(archive) as f:
        f.extractall(".",filter="data")
    folder="whisper.cpp-"+REV
    cmd=[["cmake","-S",folder,"-B","build","-DCMAKE_BUILD_TYPE=Release","-DGGML_NATIVE=OFF",
          "-DWHISPER_BUILD_TESTS=OFF","-DWHISPER_BUILD_SERVER=OFF","-DWHISPER_CURL=OFF"],
         ["cmake","--build","build","--target","whisper-cli","-j","3"]]
    scratch=Path('compiler_tmp').resolve()
    scratch.mkdir(exist_ok=True)
    os.environ['TMPDIR']=str(scratch)
    with open("build.txt","wb") as f:
        for z in cmd:
            subprocess.run(z,check=True,stdout=f,stderr=subprocess.STDOUT)
    print("ready",flush=True)


if __name__=="__main__":
    with ThreadPoolExecutor(2) as pool:
        for task in [pool.submit(weights),pool.submit(build)]:
            try:
                task.result()
            except Exception as exc:
                print(type(exc).__name__,str(exc)[:125])

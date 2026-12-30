"""Fetch only the locked public Maven files. Offline verification needs no resolver."""
from pathlib import Path
import concurrent.futures as cf
import hashlib,json,sys,zipfile
import urllib.request
HERE=Path(__file__).resolve().parent
SOURCES=json.loads((HERE/"SOURCES.json").read_bytes())

def require(b,reason):
    if not b:raise ValueError(reason)

def verified(record,folder,download):
    name=record["name"]
    path=folder/name
    url=record["url"]
    require(name==Path(name).name and url.startswith(("https://repo.maven.apache.org/maven2/","https://dl.google.com/dl/android/maven2/")) and url.endswith("/"+name),"source outside public manifest")
    if not path.is_file() and download:
        with urllib.request.urlopen(url,timeout=200) as response:
            b=response.read(record["size"]+1)
        require(len(b)==record["size"] and hashlib.sha256(b).hexdigest()==record["sha256"],"download digest")
        with path.open("xb") as f:f.write(b)
    require(not path.is_symlink() and path.stat().st_size==record["size"],"size changed")
    with path.open("rb") as f:require(hashlib.file_digest(f,"sha256").hexdigest()==record["sha256"],"dependency mismatch")
    if path.suffix==".aar":
        dest=path.with_suffix(".jar")
        with zipfile.ZipFile(path) as z:b=z.read("classes.jar")
        if not dest.exists() and download:
            with dest.open("xb") as f:f.write(b)
        require(not dest.is_symlink() and dest.read_bytes()==b,"aar classes")
        path=dest
    return path

def prepare(folder,download=False):
    folder=Path(folder).resolve()
    if download:folder.mkdir(exist_ok=True,parents=True)
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda x:verified(x,folder,download),SOURCES))
if __name__=="__main__":
    print(len(prepare(sys.argv[1],True)))

"""Explicit post-registration acquisition. Uses no account, API token or proxy."""
from pathlib import Path
import sys,json,hashlib
import urllib.request as request
from urllib.parse import urlparse
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from protocol import lock,paths,sources,sha,put,read_blob,need,display


class Redirect(request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        validate(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def validate(url):
    loc=urlparse(url)
    site=loc.hostname or ""
    need(loc.scheme=="https" and not loc.username and not loc.password and
         (site=="huggingface.co" or site.endswith(".huggingface.co") or site.endswith(".hf.co")),"origin")


def fetch(work,task,registered):
    need(lock(work,task)==registered,"registration")
    private,area=paths(work,task)
    private.mkdir(mode=0o700,parents=True,exist_ok=True)
    hashes={}
    client=request.build_opener(request.ProxyHandler({}),Redirect())
    for record in sources(task):
        name=Path(record["path"]).name
        output=private/name
        if not output.exists():
            uri="https://huggingface.co/datasets/{}/resolve/{}/{}".format(
                record["name"],record["revision"],record["path"])
            validate(uri)
            with client.open(uri,timeout=60) as f:
                validate(f.url)
                need(f.status==200)
                data=f.read(record["bytes"]+1)
            need(len(data)==record["bytes"],"length")
            if record.get("sha256"):
                need(sha(data)==record["sha256"],"payload")
            else:need(hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==record["git"],"source")
            put(output,data)
        hashes[name]=sha(read_blob(private,record))
    return hashes


if __name__=="__main__":
    _,work,task,registered=sys.argv
    print(display(fetch(Path(work).resolve(),task,registered)).decode(),end="")

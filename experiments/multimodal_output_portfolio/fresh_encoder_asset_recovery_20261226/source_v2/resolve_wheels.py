"""Resolve missing exact-version wheel identities only; never installs."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote,unquote,urljoin,urlsplit
from urllib.request import Request,ProxyHandler,build_opener
import json
import os
import platform
import re
import time
from recovery_common import stable,parse,sha,write_all,Redirects,public_location
from prior_inputs import admit

def canonical_name(s):return re.sub(r"[-_.]+","-",s).lower()
def compatible(filename,version):
    if not re.fullmatch(r"[A-Za-z0-9_.+\-]+\.whl",filename):return None
    parts=filename[:-4].split("-")
    if len(parts) not in (5,6) or parts[1]!=version:return None
    py,abi,plats=parts[-3:];ps=py.split(".");aa=abi.split(".")
    pyok="py3" in ps and "none" in aa
    rank=0 if pyok else 1
    if "cp312" in ps and ("cp312" in aa or "abi3" in aa):pyok=True
    if "abi3" in aa:
        for p in ps:
            if re.fullmatch(r"cp3[0-9]{1,2}",p) and 37<=int(p[2:])<=312:pyok=True
    if not pyok:return None
    libc=platform.libc_ver()
    if libc[0]!="glibc":raise ValueError("fixed Linux glibc metadata profile")
    limit=tuple(int(x) for x in libc[1].split(".")[:2])
    def allowed(p):
        if p in ("any","manylinux2014_x86_64","manylinux2010_x86_64","manylinux1_x86_64","linux_x86_64"):return True
        m=re.fullmatch(r"manylinux_([0-9]+)_([0-9]+)_x86_64",p)
        return bool(m) and tuple(map(int,m.groups()))<=limit
    if not any(allowed(p) for p in plats.split(".")):return None
    return (rank,filename)
def metadata(g,url,name,cap,head=False):
    if name in g.prior_metadata:
        saved=g.prior_metadata[name]
        if saved["request"]!={"origin":public_location(url),"head":head} or head:
            raise ValueError("one matching completed original metadata request")
        raw=saved["raw"]
        if len(raw)>cap:raise ValueError("reused metadata cap")
        record=g.put("metadata/"+name,raw)
        g.event("metadata_reused_return_retained",{"original":saved["return"],"copied":record})
        g.metadata_reused_returns+=1
        return raw
    if head and g.approved_cpu_heads.get(name)!=url:
        raise ValueError("exact wheel URL selected from official index")
    u=urlsplit(url)
    if u.scheme!="https" or u.hostname not in ("pypi.org","download.pytorch.org","download-r2.pytorch.org") or u.port not in (None,443) or u.username or u.password or u.query or u.fragment:
        raise ValueError("official fixed metadata origin")
    g.gate();g.event("metadata_request",{"origin":public_location(url),"head":head})
    p=g.root/"metadata"/name;p.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);total=0;chunks=[]
    try:
        req=Request(url,method="HEAD" if head else "GET",headers={"Accept-Encoding":"identity","User-Agent":"hepta-fixed-wheel-metadata/1"})
        g.gate();g.metadata_new_attempts+=1
        with build_opener(ProxyHandler({}),Redirects(g)).open(req,timeout=max(.001,min(30,g.deadline-time.monotonic()))) as r:
            headers={"status":r.status,"content_length":r.headers.get("Content-Length"),
                     "content_encoding":r.headers.get("Content-Encoding"),"location":public_location(r.url)}
            if head:
                raw=json.dumps(headers,sort_keys=True).encode();write_all(fd,raw);chunks=[raw];total=len(raw)
            else:
                while True:
                    g.gate();raw=r.read(65536)
                    if not raw:break
                    write_all(fd,raw);chunks.append(raw);total+=len(raw)
                    if total>cap:raise ValueError("fixed metadata byte cap")
            os.fsync(fd)
            if r.status!=200 or r.headers.get("Content-Encoding") not in (None,"identity"):raise ValueError("complete metadata response")
        result=b"".join(chunks)
        if stable(p,cap)!=result:raise ValueError("complete metadata readback")
        g.event("metadata_return_retained",{"path":str(p),"bytes":total,"sha256":sha(result),"headers":headers})
        return headers if head else result
    finally:
        try:os.fsync(fd)
        finally:os.close(fd)
class Links(HTMLParser):
    def __init__(self):super().__init__();self.items=[]
    def handle_starttag(self,tag,attrs):
        if tag.lower()=="a":
            d=dict(attrs)
            if "href" in d:
                if len(self.items)>=32768 or len(d["href"])>8192:raise ValueError("fixed index link bound")
                self.items.append(d["href"])
def run(g):
    previous=admit(g,"resolve");g.prior_metadata=previous["metadata"]
    g.metadata_new_attempts=0;g.metadata_reused_returns=0;g.approved_cpu_heads={}
    old=parse(stable(g.source/"WHEEL_LOCK.original.json",131072))
    lock=parse(stable(g.source/"RUNTIME_LOCK.original.json",65536))
    rows={x["name"]:dict(x) for x in old["wheels"]}
    missing=dict(old["reused"]);missing["pip"]=old["pip_version"]
    if len(rows)!=24 or len(missing)!=15 or set(rows)&set(missing):raise ValueError("fixed 24+14+pip membership")
    actual_requests=0
    for name,version in sorted(missing.items()):
        if name in ("torch","torchvision"):
            index="https://download.pytorch.org/whl/cpu/"+name+"/"
            raw=metadata(g,index,name+".index.html",8388608);actual_requests+=1
            parser=Links();parser.feed(raw.decode("utf8","strict"));choices=[]
            for href in parser.items:
                full=urljoin(index,href);u=urlsplit(full);fn=unquote(u.path.rsplit("/",1)[-1])
                rank=compatible(fn,version)
                if rank is None or u.scheme!="https" or u.hostname not in ("download.pytorch.org","download-r2.pytorch.org") or u.query:continue
                if canonical_name(fn.split("-")[0])!=name:continue
                m=re.fullmatch(r"sha256=([0-9a-f]{64})",u.fragment)
                if m:choices.append((rank,full.split("#",1)[0],m.group(1),fn))
            if not choices:raise ValueError("exact fixed CPU wheel absent")
            _,url,pin,filename=sorted(set(choices))[0]
            g.approved_cpu_heads[name+".head.json"]=url
            header=metadata(g,url,name+".head.json",16384,head=True);actual_requests+=1
            size=int(header["content_length"])
            rows[name]={"name":name,"version":version,"filename":filename,"url":url,"bytes":size,"sha256":pin,
                        "origin":"official exact CPU index; not old wheel-byte equivalence"}
        else:
            url="https://pypi.org/pypi/"+quote(name,safe="")+"/"+quote(version,safe="")+"/json"
            raw=metadata(g,url,name+".version.json",1048576);actual_requests+=1
            obj=parse(raw)
            if canonical_name(obj["info"]["name"])!=name or obj["info"]["version"]!=version:raise ValueError("fixed distribution version")
            choices=[]
            for row in obj["urls"]:
                rank=compatible(row["filename"],version)
                u=urlsplit(row["url"])
                pin=row.get("digests",{}).get("sha256")
                if (rank is not None and row["packagetype"]=="bdist_wheel" and row.get("yanked") is False
                    and u.scheme=="https" and u.hostname=="files.pythonhosted.org" and not u.query and not u.fragment
                    and re.fullmatch("[0-9a-f]{64}",pin or "")):
                    choices.append((rank,row))
            if not choices:raise ValueError("exact fixed PyPI wheel absent")
            row=sorted(choices,key=lambda x:x[0])[0][1]
            rows[name]={"name":name,"version":version,"filename":row["filename"],"url":row["url"],
                        "bytes":row["size"],"sha256":row["digests"]["sha256"],"origin":"official exact-version PyPI metadata"}
        r=rows[name]
        if type(r["bytes"]) is not int or not 0<r["bytes"]<=536870912:raise ValueError("per-wheel byte admission")
        g.event("resolved_exact_wheel",r)
    if {n:r["version"] for n,r in rows.items()}!=lock["packages"]:raise ValueError("complete old package set")
    if sum(r["bytes"] for r in rows.values())>2147483648:raise ValueError("total wheel byte admission")
    answer={"schema":"hepta.resolved-old-encoder-wheels.v1","python":"3.12.3",
       "expected_environment_lock_sha256":sha(stable(g.source/"RUNTIME_LOCK.original.json",65536)),
       "wheels":[rows[n] for n in sorted(rows)],"network_metadata_requests":g.metadata_new_attempts,
       "reused_original_metadata_returns":g.metadata_reused_returns,
       "logical_complete_metadata_returns":actual_requests,
       "expected_successful_metadata_requests":17,"science_calls":0,"installed":False,
       "not_a_complete_historical_filesystem_image":True}
    if actual_requests!=17 or g.metadata_new_attempts!=4 or g.metadata_reused_returns!=13:
        raise ValueError("fixed four new and thirteen reused metadata returns")
    saved=g.put("RESOLVED_WHEELS.json",answer)
    return {"resolved_wheels":saved,"wheels":39,"metadata_requests":g.metadata_new_attempts,
            "reused_metadata_returns":g.metadata_reused_returns,"complete_logical_returns":actual_requests,
            "requires_new_root_success_and_hash_authorization_before_install":True}

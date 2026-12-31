import hashlib,io,json,os,pathlib,stat,sys,tarfile
cfg=json.loads(sys.stdin.read())
p=pathlib.Path(cfg["archive"])
before=p.stat()
raw=p.read_bytes()
assert len(raw)==cfg["bytes"] and hashlib.sha256(raw).hexdigest()==cfg["sha256"]
outdir=pathlib.Path(cfg["output"])
outdir.mkdir(exist_ok=False)
members=[]
with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as tf:
    all_members=tf.getmembers()
    assert len(all_members)==63
    names=set()
    total=0
    for m in all_members:
        pure=pathlib.PurePosixPath(m.name)
        assert m.isfile() and not pure.is_absolute() and ".." not in pure.parts and m.name not in names
        names.add(m.name)
        assert 0<=m.size<=1048576
        total+=m.size
        assert total<=8388608
        data=tf.extractfile(m).read(m.size+1)
        assert len(data)==m.size
        members.append({"path":m.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
after=p.stat()
assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
assert hashlib.sha256(p.read_bytes()).hexdigest()==cfg["sha256"]
result={"schema":"hepta.root.capacity-v42.tar-saved-audit.v1","status":"PASS","archive":cfg["archive"],"archive_bytes":len(raw),"archive_sha256":cfg["sha256"],"members":members,"member_count":len(members),"expanded_bytes":total,"original_unchanged":True,"tar_extracted":False,"candidate_or_rust_calls":0}
text=json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n"
dest=outdir/"RESULT.json"
with dest.open("x") as f:f.write(text)
print(json.dumps({"path":str(dest),"bytes":len(text.encode()),"sha256":hashlib.sha256(text.encode()).hexdigest(),"status":"PASS","members":len(members),"expanded_bytes":total}))

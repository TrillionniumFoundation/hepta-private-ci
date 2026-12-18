import base64,hashlib,json,os,pathlib,sys
worker=base64.b64decode(sys.argv[1],validate=True)
protocol=base64.b64decode(sys.argv[2],validate=True)
assert hashlib.sha256(worker).hexdigest()==sys.argv[3]
assert hashlib.sha256(protocol).hexdigest()==sys.argv[4]
p=json.loads(protocol)
expected="/home/qq/.local/state/hepta-research/wsp601614-theta200m-20261218-v1/archives_reproduction_v1/batch_transport_control_v1"
root=pathlib.Path(p["control_root"])
assert str(root)==expected and root.parent.resolve()==root.parent
root.mkdir(mode=0o700,exist_ok=False)
for name,raw in [("copy_sidecars.py",worker),("PROTOCOL_FROZEN.json",protocol)]:
 fd=os.open(root/name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o400)
 with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
print(json.dumps({"stage":"byte_transport_control_frozen","worker_sha256":sys.argv[3],"protocol_sha256":sys.argv[4],"new_model":0,"new_archive":0}),flush=True)
sys.argv=[str(root/"copy_sidecars.py"),"--protocol",str(root/"PROTOCOL_FROZEN.json"),"--sha256",hashlib.sha256(protocol).hexdigest()]
exec(compile(worker,str(root/"copy_sidecars.py"),"exec"),{"__name__":"__main__","__file__":str(root/"copy_sidecars.py")})

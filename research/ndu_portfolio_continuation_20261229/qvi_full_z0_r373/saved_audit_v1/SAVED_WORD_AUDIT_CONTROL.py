import os,sys,json,resource,pathlib,time
assert sys.flags.isolated==1 and sys.flags.no_site==1 and sys.dont_write_bytecode
resource.setrlimit(resource.RLIMIT_CPU,(60,60))
resource.setrlimit(resource.RLIMIT_AS,(805306368,805306368))
resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
allowed=sorted(os.sched_getaffinity(0))
assert allowed
os.sched_setaffinity(0,{allowed[0]})
current=os.getpriority(os.PRIO_PROCESS,0)
if current<15:
 os.nice(15-current)
root=pathlib.Path("/home/qian-qi/ndu-qvi-full-z0-r373-282018-v1")
assert not (root/"saved_word_audit_actual_v1").exists()
receipt={"schema":"hepta.qvi.saved-audit.resources.applied.v1",
"scope":"single-exec-process","aggregate_or_process_group_quiescence_claimed":False,
"python":sys.version,"executable":sys.executable,"affinity":sorted(os.sched_getaffinity(0)),
"nice":os.getpriority(os.PRIO_PROCESS,0),"cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
"address_space":list(resource.getrlimit(resource.RLIMIT_AS)),
"file_size":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
"descriptors":list(resource.getrlimit(resource.RLIMIT_NOFILE)),
"core":list(resource.getrlimit(resource.RLIMIT_CORE)),"monotonic_before_exec":time.monotonic()}
body=(json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode()
fd=os.open(root/"SAVED_WORD_RESOURCE.applied.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
with os.fdopen(fd,"wb") as f:
 assert f.write(body)==len(body)
 f.flush()
 os.fsync(f.fileno())
argv=["/usr/bin/python3","-I","-S","-B",str(root/"saved_word_audit_source_v1"/"AUDIT_QVI_SAVED_V1.py"),
"--inputs","/home/qian-qi/.local/state/hepta-compute/jobs/c653ecc6ef6edc1211929a45486a24897bd4668008a29f3d4e868721647560d4/outputs/artifacts",
"--manifest",str(root/"QVI_SAVED_AUDIT_INPUTS.actual.json"),
"--manifest-sha256","d7ac8ad7a124f9ce78487ac5c627f0a611d7c2160b3a1e89080133a64dbf5aed",
"--source-freeze",str(root/"saved_word_audit_source_v1"/"SOURCE_FREEZE.json"),
"--freeze-sha256","7a05c7601fe1746945f63ded93be810eebaaf86cbe81fb4d7df9015538c313e9",
"--output",str(root/"saved_word_audit_actual_v1")]
print(json.dumps({"resource_controls_applied":True,"science_calls":0}),flush=True)
os.execv(argv[0],argv)

"""Read only every pinned v2 cache byte and 18 Native identities; publish no cache mutations."""
import fcntl,hashlib,json,lzma,os,resource,stat,sys,time,traceback
from pathlib import Path
payload=json.load(sys.stdin)
out=Path("/home/qian-qi/.cache/ndu-native-offline-cache-copy-readback-282018167c22-v1")
source=Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v2/execution_v1/cargo_home")
original=Path("/home/qian-qi/.cache/ndu-native-offline-cache-inputs-282018167c22-v2/PINNED_CACHE_INPUTS.json.xz")
v3=Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v3")
started,cpu=time.monotonic(),time.process_time()
out.mkdir(exist_ok=False,mode=0o700)
def encode(obj):return (json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n").encode()
def put(name,data):
 if not isinstance(data,bytes):data=encode(data)
 path=out/name
 with path.open("xb") as h:h.write(data);h.flush();os.fsync(h.fileno())
 return dict(path=str(path),bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def need(test,code):
 if not test:raise ValueError(code)
def budget():
 if time.monotonic()-started>=25:raise TimeoutError("READ_ONLY_AUDIT_WALL_LIMIT")
def fixed_file(path,pin):
 budget()
 before=path.stat(follow_symlinks=False)
 need(stat.S_ISREG(before.st_mode) and before.st_size==pin["bytes"] and before.st_size<=268435456,"REGULAR_PIN_SIZE")
 fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
 digest,count=hashlib.sha256(),0
 with os.fdopen(fd,"rb") as h:
  opened=os.fstat(h.fileno())
  need((opened.st_dev,opened.st_ino)==(before.st_dev,before.st_ino),"OPEN_IDENTITY")
  while True:
   budget();block=h.read(1048576)
   if not block:break
   count+=len(block);need(count<=pin["bytes"],"SOURCE_GREW");digest.update(block)
  after=os.fstat(h.fileno())
 fields=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode")
 need(all(getattr(before,k)==getattr(after,k) for k in fields),"CHANGED_DURING_READ")
 need(count==pin["bytes"] and digest.hexdigest()==pin["sha256"],"CONTENT_IDENTITY")
 return dict(bytes=count,sha256=digest.hexdigest(),mode=stat.S_IMODE(after.st_mode))
put("SOURCE_AUDIT.py",payload["source"].encode())
put("PRE_REGISTERED.json",dict(fixed_files=2511,fixed_bytes=411184266,wall_seconds=25,H_seconds=30,
 RAM_bytes=268435456,CPU_percent=100,cache_source=str(source),original_manifest=str(original),
 new_Cargo_calls=0,new_model_calls=0,new_lp_calls=0,new_Native_calls=0,original_mutations=0))
failure,checks,native_rows,derived=None,[],[],None
lock_fd=None
try:
 lock_fd=os.open(source.parent/"OWNER.lock",os.O_RDONLY|os.O_CLOEXEC)
 fcntl.flock(lock_fd,fcntl.LOCK_SH|fcntl.LOCK_NB)
 packed=original.read_bytes()
 need(len(packed)==117664 and hashlib.sha256(packed).hexdigest()=="f0df5d8fab26e7f874511c89e939e6dcc51e557d182893e2a2c780a8392f7589","ORIGINAL_INPUT_PIN")
 decoder=lzma.LZMADecompressor();plain=decoder.decompress(packed,max_length=1048577)
 need(decoder.eof and not decoder.unused_data and len(plain)==523946
      and hashlib.sha256(plain).hexdigest()=="678d34c07e482f3b691b08f8bec85f663b77b5d5e3cd2259ef56acef37db431e","ORIGINAL_INPUT_PLAIN")
 selected=json.loads(plain);need(len(selected["files"])==2511 and selected["total_bytes"]==411184266,"FIXED_INPUT_SET")
 for pin in selected["files"]:
  name=Path(pin["relative"]);need(not name.is_absolute() and ".." not in name.parts,"PIN_PATH")
  try:
   actual=fixed_file(source/name,pin)
   need(actual["mode"]==pin["mode"],"PIN_MODE")
   checks.append(dict(relative=str(name),status="verified",**actual))
  except Exception as error:
   checks.append(dict(relative=str(name),status="failed",type=type(error).__name__,message=str(error)))
 need(len(checks)==2511 and all(r["status"]=="verified" for r in checks),"OWNED_CACHE_NOT_IDENTICAL")
 before=json.loads((v3/"execution_v1/stages/prepare_owned/RESULT.json").read_bytes())["evidence"]["native_before"]
 config=json.loads((v3/"CONFIG.json").read_bytes());native=Path(config["native_checkout"])
 for pin in before["files"]:
  path=native/pin["path"]
  try:
   actual=fixed_file(path,pin);st=path.stat(follow_symlinks=False)
   need(st.st_mode==pin["mode"] and st.st_mtime_ns==pin["mtime_ns"],"NATIVE_METADATA_DIFFERENCE")
   native_rows.append(dict(path=pin["path"],status="unchanged",**actual,mtime_ns=st.st_mtime_ns))
  except Exception as error:
   native_rows.append(dict(path=pin["path"],status="failed",type=type(error).__name__,message=str(error)))
 lock_check=fixed_file(native/"codex-rs/Cargo.lock",before["lock"])
 need(len(native_rows)==18 and all(r["status"]=="unchanged" for r in native_rows),"NATIVE_POSTFAILURE_READBACK")
 readbacks=put("FILE_READBACKS.json",dict(source=str(source),files=checks,all_2511_same=True,total_bytes=411184266))
 native_record=put("NATIVE_READBACK.json",dict(scope="independent post-failure 18 critical files and original lock; not backfilled into failed v3 RESULT",
   original_failed_result_sha256="1084e0e486d6cf569706d4c667af3f91b55dc9eba19c9206ed0a26ebdfbcd3a5",files=native_rows,lock=lock_check))
 new=dict(selected);new["source_root"]=str(source)
 new["owned_copy_derivation"]=dict(original_source_root=selected["source_root"],
   original_input_manifest_sha256="678d34c07e482f3b691b08f8bec85f663b77b5d5e3cd2259ef56acef37db431e",
   file_entries_unchanged=True,content_and_modes_unchanged=True,actual_readbacks=readbacks,
   prior_copy_result_sha256="1456fbd17963ca46c6940c55920ce5bbf0dde639f750d6740b2eae87d628cca6")
 need(new["files"]==selected["files"],"NO_NEW_FILE_OR_VERSION")
 derived_plain=encode(new);derived=put("PINNED_CACHE_INPUTS.json",derived_plain)
 packed_new=put("PINNED_CACHE_INPUTS.json.xz",lzma.compress(derived_plain,preset=6))
except Exception as error:
 failure=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
 if not (out/"FILE_READBACKS.json").exists():readbacks=put("FILE_READBACKS.json",dict(source=str(source),files=checks,all_2511_same=False))
 if not (out/"NATIVE_READBACK.json").exists():native_record=put("NATIVE_READBACK.json",dict(files=native_rows,completed=False))
finally:
 if lock_fd is not None:os.close(lock_fd)
usage=resource.getrusage(resource.RUSAGE_SELF)
result=dict(schema="hepta.native-offline-owned-cache-readback.v1",failure=failure,cache_source=str(source),
 actual_files_verified=sum(r["status"]=="verified" for r in checks),actual_cache_bytes_verified=sum(r.get("bytes",0) for r in checks if r["status"]=="verified"),
 native_critical_files_checked=len(native_rows),native_critical_unchanged=sum(r["status"]=="unchanged" for r in native_rows),
 input_manifest=derived,packed_manifest=None if derived is None else packed_new,readbacks=readbacks,native_readback=native_record,
 original_sources_mutated=False,original_failure_backfilled=False,new_Cargo_calls=0,new_model_calls=0,new_LP_calls=0,
 wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu,peak_rss_kib=usage.ru_maxrss)
item=put("RESULT.json",result);print(json.dumps(dict(result=item,failure=failure,verified=result["actual_files_verified"]),sort_keys=True))
sys.exit(0 if failure is None else 1)

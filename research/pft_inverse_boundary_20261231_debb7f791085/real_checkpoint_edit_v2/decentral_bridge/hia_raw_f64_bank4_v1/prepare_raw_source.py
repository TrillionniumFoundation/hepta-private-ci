"""Bound original F64 byte slicing only: no NumPy, matrix, model or Gram."""
import ast,base64,hashlib,io,json,os,resource,signal,struct,sys,time,traceback,zipfile
from pathlib import Path
ARCHIVE_NAME="PFT_Exact_Physical_Prior_B_Recovery_Actual_20261231_R1.private.zip"
ARCHIVE_SHA="0ca3e1cfb4dd2e8b19d34b427292a3b12307e8ef936a605d3dca8392b519e183"
ARCHIVE_BYTES=2448597
REDUCTION_SHA="fcea638c255abfbe087866d3e9fc84de861f40322110743070005aa9d51a8459"
RECOVERY_SHA="c4dea40d4c72379024977983e263e0397d0e0fd5ef678bfa1e2f52f916376076"
PINS={
"configured_parent":{"npz_bytes":1397049,"npz_sha256":"525a0b635a8673a74348196c32a2608a8160b5c9d5c11fe6978735fd5d7341b7","basis":"135e74be84f8148eb34cdff82ce8a06a7a64a1b9595cd49b55097e8173e6a54f","lift_bytes":40145,"lift_sha256":"6b97fda536d8995c4d98f213a082169d6dfde539a155238d2de9770d6df428b8"},
"latest_retained":{"npz_bytes":1397044,"npz_sha256":"88c1f9929a8059618a1de2292781e695826f6d62dc270522ad948b6a47c78778","basis":"f8f016ca68a77ca9b4d63f513c6ac2704d2ec827833d89e25ab4f7aed83979d9","lift_bytes":40151,"lift_sha256":"acd84f6a7fab8ce7bed13cb45dbae6e8098769acc828bc915334b81a46be0d9c"}}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")
def unique_pairs(items):
 out={}
 for k,v in items:
  if k in out:raise ValueError("duplicate JSON key")
  out[k]=v
 return out
def parse(raw):return json.loads(raw,object_pairs_hook=unique_pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def verify(raw,n,h):
 if len(raw)!=n or sha(raw)!=h:raise ValueError("byte identity mismatch")
 return raw
def exclusive(path,raw):
 with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
def npy(raw,descr,shape):
 if raw[:6]!=b"\x93NUMPY" or raw[6:8] not in (b"\x01\x00",b"\x02\x00"):raise ValueError("NPY version")
 hsize=2 if raw[6]==1 else 4
 if len(raw)<8+hsize:raise ValueError("NPY header")
 hlen=int.from_bytes(raw[8:8+hsize],"little");start=8+hsize+hlen
 if not 1<=hlen<=4096 or start>len(raw):raise ValueError("bounded NPY header")
 h=ast.literal_eval(raw[8+hsize:start].decode("ascii"))
 if set(h)!={"descr","fortran_order","shape"} or h["descr"]!=descr or h["fortran_order"] is not False:raise ValueError("NPY dtype/order")
 if type(h["shape"]) is not tuple or any(type(v) is not int or v<0 for v in h["shape"]):raise ValueError("NPY shape")
 if shape is not None and h["shape"]!=shape:raise ValueError("NPY fixed shape")
 size=1
 for v in h["shape"]:size*=v
 if size*(8 if descr=="<f8" else 1)!=len(raw)-start:raise ValueError("NPY exact data extent")
 return raw[start:],h
def lift(word):
 sign=word>>63;exp=(word>>52)&2047;fraction=word&((1<<52)-1)
 if exp==0 and fraction==0:return 0
 if not 899<=exp<=1022:raise ValueError("selected F64 domain")
 mag=(1<<52)|fraction
 if exp<951:
  d=951-exp
  if mag&((1<<d)-1):raise ValueError("selected F64 grid")
  mag>>=d
 else:mag<<=exp-951
 if not 0<mag<1<<124:raise ValueError("selected integer domain")
 return -mag if sign else mag
def bound():
 resource.setrlimit(resource.RLIMIT_CPU,(5,6))
 resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
 resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
 resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.nice(15)
 signal.alarm(15)
 return {"cpu_soft_seconds":5,"cpu_hard_seconds":6,"AS_bytes":256<<20,"FSIZE_bytes":4<<20,"NOFILE":64,"wall_alarm_seconds":15,"affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),"admission":"local bounded original-byte preparation; not HeptaRuntime or Colab"}
def prepare(origin,out):
 raw=verify((origin/ARCHIVE_NAME).read_bytes(),ARCHIVE_BYTES,ARCHIVE_SHA)
 reduction=(origin/"origin/protected_reduction.py").read_bytes()
 if sha(reduction)!=REDUCTION_SHA:raise ValueError("array identity definition pin")
 results=[]
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  recovery=z.read("recover_basis.py")
  if sha(recovery)!=RECOVERY_SHA:raise ValueError("original recovery source pin")
  exclusive(out/"recover_basis.original.py",recovery)
  exclusive(out/"protected_reduction.original.py",reduction)
  for parent,p in PINS.items():
   member="basis_recovery_attempt1/payload/"+parent+".basis.private.npz"
   nr=verify(z.read(member),p["npz_bytes"],p["npz_sha256"])
   with zipfile.ZipFile(io.BytesIO(nr)) as nz:
    if sorted(nz.namelist())!=["basis.npy","metadata_json.npy"]:raise ValueError("NPZ members")
    br=nz.read("basis.npy");data,bh=npy(br,"<f8",(768,224))
    mr=nz.read("metadata_json.npy");mb,mh=npy(mr,"|u1",None)
    if len(mh["shape"])!=1 or len(mb)>65536:raise ValueError("metadata size")
    metadata=parse(mb)
   finite_count=0
   for (word,) in struct.iter_unpack("<Q",data):
    if ((word>>52)&2047)==2047:raise ValueError("nonfinite original B")
    finite_count+=1
   # Identical canonical header and C-order bytes to the pinned original function.
   array_sha=sha(b'{"dtype":"<f8","shape":[768,224]}\n'+data)
   if array_sha!=p["basis"]:raise ValueError("original array identity")
   if (metadata["schema"]!="pft.bound-physical-basis-source.private.v1" or metadata["parent"]!=parent or metadata["basis_array_identity"]!=array_sha or metadata["basis_shape"]!=[768,224] or metadata["basis_dtype"]!="<f8"):raise ValueError("original metadata binding")
   lr=verify((origin/"origin"/(parent+".B_first32x32.private.json")).read_bytes(),p["lift_bytes"],p["lift_sha256"]);old=parse(lr)
   if old["schema"]!="pft.original-B-trigram-lift-record.v1" or old["parent"]!=parent or old["source_archive_sha256"]!=ARCHIVE_SHA or old["source_npz"]!={"bytes":len(nr),"sha256":sha(nr)}:raise ValueError("lift source bytes")
   if old["basis_array_identity"]!=array_sha or old["source_identity"]!=metadata["source_identity"] or old["source_identity"]["basis"]!=array_sha:raise ValueError("source graph identity")
   if old["source_basis_shape"]!=[768,224] or old["shape"]!=[32,32] or old["ordered_coordinate_columns"]!=list(range(32)) or old["ordered_physical_rows"]!=list(range(32)):raise ValueError("selection identity")
   if old["source_exponent"]!=124 or old["Gram_denominator_exponent"]!=248 or old["weight_exponent"]!=0 or old["integer_weights"]!=["1"]*32 or old["quantization"] is not False or old["residual_column_appended"] is not False:raise ValueError("unit exact-source contract")
   selected=b"".join(data[(r*224)*8:(r*224+32)*8] for r in range(32))
   if len(selected)!=8192:raise ValueError("selection extent")
   values=[lift(w) for (w,) in struct.iter_unpack("<Q",selected)]
   if len(old["signed_rows"])!=32 or any(len(row)!=32 for row in old["signed_rows"]):raise ValueError("old lift shape")
   if any(type(s) is not str or str(int(s))!=s for row in old["signed_rows"] for s in row):raise ValueError("canonical old integer")
   if values!=[int(s) for row in old["signed_rows"] for s in row]:raise ValueError("selected original float versus old lift")
   new=struct.pack("<QQ",32,32)+selected
   name=parent+".original_f64_first32x32.bin"
   exclusive(out/name,new);exclusive(out/(parent+".metadata.original.private.json"),mb);exclusive(out/(parent+".lift.original.private.json"),lr)
   result={"parent":parent,"input":{"filename":name,"bytes":len(new),"sha256":sha(new),"schema":"pft.original-binary64-le-unit-Gram-source124.v1"},"shape":[32,32],"ordered_rows":list(range(32)),"ordered_columns":list(range(32)),"source_exponent":124,"Gram_denominator_exponent":248,"unit_weights":True,"source_archive":{"bytes":len(raw),"sha256":sha(raw)},"source_npz":{"member":member,"bytes":len(nr),"sha256":sha(nr)},"basis_npy":{"bytes":len(br),"sha256":sha(br),"header":bh},"basis_array_identity":array_sha,"original_metadata":{"bytes":len(mb),"sha256":sha(mb),"npy_bytes":len(mr),"npy_sha256":sha(mr)},"source_identity":metadata["source_identity"],"old_lift":{"bytes":len(lr),"sha256":sha(lr)},"all_original_B_values_checked_finite":finite_count,"selected_integer_equalities":len(values),"raw_copy":"original B C-order payload bytes; no float roundtrip or reconstruction from lift"}
   results.append(result)
 return results
def main():
 origin=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve()
 out.mkdir(mode=0o700,parents=True,exist_ok=False)
 limits=bound();wall=time.perf_counter_ns();cpu=time.process_time_ns()
 source=Path(__file__).read_bytes();exclusive(out/"prepare_raw_source.py",source)
 result={"schema":"pft.original-F64-prefix-preparation.v1","attempt":"raw-f64-source-bind-r1","status":"RUNNING","limits":limits,"source":{"bytes":len(source),"sha256":sha(source)},"array_identity_definition_sha256":REDUCTION_SHA,"original_recovery_source_sha256":RECOVERY_SHA,"native_calls":0,"Gram_evaluations":0,"matrix_operations":0,"model_loads":0,"model_forwards":0,"training_steps":0}
 ok=False
 try:
  result["parents"]=prepare(origin,out);result["status"]="COMPLETED_ORIGINAL_F64_BYTE_BINDING";ok=True
 except BaseException as e:
  result["status"]="FAILED_ORIGINAL_F64_BYTE_BINDING";result["exception"]={"type":type(e).__name__,"message":str(e)}
  exclusive(out/"TRACE.private.txt",traceback.format_exc().encode())
 result["preparation_cpu_ns"]=time.process_time_ns()-cpu;result["preparation_wall_ns"]=time.perf_counter_ns()-wall
 result["cost_scope"]="source checks, decompression, full finite/array identity checks, selected 2048 exact lift equalities and raw writes; imports/resource setup and later packaging excluded"
 exclusive(out/"RESULT.private.json",canonical(result))
 files=[]
 for path in sorted(out.iterdir()):
  if path.is_file():
   b=path.read_bytes();files.append({"path":path.name,"bytes":len(b),"sha256":sha(b)})
 exclusive(out/"MANIFEST.private.json",canonical({"schema":"pft.raw-source-preparation-artifacts.v1","files":files}))
 pc=time.process_time_ns();pw=time.perf_counter_ns();bio=io.BytesIO()
 with zipfile.ZipFile(bio,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for path in sorted(out.iterdir()):
   if path.is_file():z.writestr(path.name,path.read_bytes())
 archive=bio.getvalue();archive_path=out.parent/(out.name+".private.zip")
 exclusive(archive_path,archive);d=os.open(out,os.O_RDONLY|os.O_DIRECTORY);os.fsync(d);os.close(d)
 packaging={"cpu_ns":time.process_time_ns()-pc,"wall_ns":time.perf_counter_ns()-pw}
 signal.alarm(0)
 print(json.dumps({"result":result,"archive":{"path":str(archive_path),"bytes":len(archive),"sha256":sha(archive)},"packaging":packaging,"archive_base64":base64.b64encode(archive).decode()},sort_keys=True))
 return 0 if ok else 1
if __name__=="__main__":raise SystemExit(main())

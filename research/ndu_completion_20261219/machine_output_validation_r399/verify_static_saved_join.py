"""Bounded saved-byte/source joins only; no candidate import or Tensor decoding."""
import difflib,hashlib,json,os,pathlib,resource,signal,stat,traceback
ROOT=pathlib.Path("/home/agent/ndu-r399-recovery/proof/machine_output_validation_v1")
OUT=pathlib.Path("/home/agent/ndu-r399-native-recovery-v2/machine_validation_peer_v1")
resource.setrlimit(resource.RLIMIT_CPU,(10,15))
resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE,(1024**2,1024**2))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
def timeout(sig,frame):raise TimeoutError("saved-only source join 20 second limit")
signal.signal(signal.SIGALRM,timeout);signal.alarm(20)
R=dict(schema="hepta.r399.machine-compact.static-saved-join.v1",passed=False,checks=0,
       candidate_imports=0,Tensor_deserializations=0,model_calls=0,optimizer_calls=0,H_calls=0,
       original_inputs=[],runtime_inputs=[],diffs=[],primary=None)
def need(v,label):
 if not v:raise ValueError(label)
 R["checks"]+=1
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def sig(s):return tuple(getattr(s,n) for n in ("st_dev","st_ino","st_mode","st_uid","st_gid","st_nlink","st_size","st_mtime_ns","st_ctime_ns"))
def read(p,expected=None):
 st=p.lstat();need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size<=4*1024**2,"bounded regular saved file")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW);primary=None
 try:
  need(sig(st)==sig(os.fstat(fd)),"saved descriptor identity")
  parts=[];total=0
  while True:
   b=os.read(fd,65536)
   if not b:break
   parts.append(b);total+=len(b);need(total<=4*1024**2,"saved read capacity")
  data=b"".join(parts)
  need(sig(st)==sig(os.fstat(fd))==sig(p.lstat()),"stable full nine")
 except BaseException as e:
  primary=e;raise
 finally:
  try:os.close(fd)
  except BaseException as e:
   R.setdefault("secondary",[]).append(dict(type=type(e).__name__,message=str(e)))
   if primary is None:raise
 if expected is not None:need(pin(data)==expected,"full saved pin "+p.name)
 return data
try:
 raw=read(ROOT/"COMPACT_FUNCTIONAL_SOURCE.packet.json",dict(bytes=213665,sha256="64ef184b990803f3f55db5da563a3a2395e3eab15751a278b3159ff7bd316c7c"))
 packet=json.loads(raw);files={f["path"]:f for f in packet["files"]}
 need(len(files)==len(packet["files"])==19,"unique nineteen frozen members")
 for n,f in files.items():need(pin(f["content"].encode())==dict(bytes=f["bytes"],sha256=f["sha256"]),"source member "+n)
 old=json.loads(read(ROOT/"FUNCTIONAL_SOURCE_CHECKPOINT.json",dict(bytes=126039,sha256="5d4c57192a2159ae006eadb4d796d69ab5f3f727b90f8e4f3c86adb76a361ac2")))
 oldf={f["filename"]:f for f in old["files"]}
 for n in ("machine_mix_common.py","machine_mix_bindings.py","machine_mix_replay.py","machine_mix_inference.py"):
  a=files["before/"+n]["content"];b=files["source/"+n]["content"]
  need(a==oldf["source/"+n]["content"],"original full before "+n)
  delta="".join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile="before/"+n,tofile="source/"+n))
  need(delta==files["diff/"+n+".patch"]["content"],"full exact unified delta "+n)
  R["diffs"].append(dict(name=n,before=pin(a.encode()),after=pin(b.encode()),patch=pin(delta.encode())))
 for n in ("machine_checkpoint.py","machine_mix_exact.py","saved_reconstruction_words.py","saved_tensor_codec.py","saved_tensor_io.py"):
  need(files["source/"+n]["content"]==oldf["source/"+n]["content"],"unchanged source "+n)
 receipt=json.loads(files["saved_data_only/AUTHORITY_BUILD_RESULT.json"]["content"])
 pins=json.loads(read(ROOT/"INPUT_PINS.json"));need(pins==receipt["prior_21_inputs"] and len(pins)==21,"complete original input table")
 original={}
 for name,p in pins.items():
  need(pathlib.Path(name).name==name,"fixed basename")
  original[name]=read(ROOT/"inputs"/name,p);R["original_inputs"].append(dict(name=name,**p))
 runtime={}
 for name,p in receipt["runtime_inputs"].items():
  runtime[name]=read(ROOT/"compact_inputs"/name,p);R["runtime_inputs"].append(dict(name=name,**p))
 need(len(runtime)==6 and sum(map(len,runtime.values()))==receipt["runtime_total_bytes"]==8156017 and
      sum(map(len,runtime.values()))<=8*1024**2,"normal six-input unchanged byte cap")
 authority=json.loads(runtime["AUTHORITY.json"])
 need(authority["all_original_21_input_pins"]==pins,"authority full original table")
 docs=("TRAINING_RESULT.json","EVALUATION.context_ndu.initial.test.json",
       "EVALUATION.context_ndu.final.test.json","INPUT_MANIFEST.json","image.config.json",
       "speech.config.json","GROUP_SELECTION.json","TEST_CURVES.json","FINAL_SOURCE_FREEZE.json")
 need(set(authority["documents"])==set(docs),"nine complete original documents")
 for name in docs:
  need(authority["documents"][name]["utf8"].encode()==original[name] and
       authority["documents"][name]["pin"]==pins[name],"whole original document "+name)
 for name in set(runtime)-{"AUTHORITY.json"}:need(runtime[name]==original[name],"direct original bytes "+name)
 extraction=json.loads(original["EXTRACTION_RESULT.json"])
 training=json.loads(original["TRAINING_RESULT.json"])
 projection=authority["projection"]
 need(authority["source_extraction_result"]==pins["EXTRACTION_RESULT.json"] and
      projection["test_result"]==extraction["work"]["splits"]["test"]["result"],"full source exact test result")
 need(projection["status"]==extraction["status"]=="PASS" and
      projection["work_status"]==extraction["work"]["status"]=="COMPLETE" and
      projection["work_entered"]==projection["work_returned"]==extraction["work_entered"]==extraction["work_returned"]==1,
      "completed original extraction")
 need(projection["run_identity"]==extraction["run_identity"]=="ndu-saved-output-extract-282018-r399-rog-v3","exact producer identity")
 for kind in ("image","speech"):
  pair=extraction["work"]["splits"]["test"]["pairs"][kind];obs=projection["observations"][kind]
  need(obs["join"]==pair["join"] and pair["join"]["status"]==pair["arithmetic"]["status"]=="COMPLETE","full prior pair join "+kind)
  for role,prefix in (("input","HELDOUT_INPUT"),("initial","INITIAL"),("final","FINAL")):
   name=prefix+".context_ndu."+kind+".test.pt";old=pair["loads"][role];codec=old["codec"];item=obs["roles"][role]
   need(old["returned"] is True and codec["status"]=="COMPLETE" and codec["load_entered"] is True and codec["load_returned"] is True,"original actual load completed")
   need(codec["archive"]["status"]=="COMPLETE" and codec["archive"]["input_pin"]==pins[name]==training["evidence"]["private_files"][name],"original physical private input")
   need(all(v["status"]=="COMPLETE" for v in codec["tensors"].values()),"all original word conversions completed")
   need(item==dict(original_file=name,original_pin=pins[name],original_load_returned=True,
        original_codec_complete=True,identities={k:v["identity"] for k,v in codec["tensors"].items()}),"exact prior complete logical identities "+name)
 joinpin=dict(bytes=269391,sha256="6c0496a5a0d87f96e944c397fd791593df088407e42d4aa92bf1fa70320be334")
 read(ROOT.parent/"saved_reconstruction_extractor_v3"/"SAVED_RESULT_JOIN.json",joinpin)
 need(authority["source_independent_saved_join"]==receipt["independent_saved_join"]==joinpin,"original independent saved join identity")
 need(all(authority[k]==0 for k in ("new_tensor_loads","new_forward_calls","new_optimizations")) and authority["projection_does_not_reconstruct_missing_receipts"] is True,"projection is saved-data only")
 R.update(passed=True,authority_pin=pin(runtime["AUTHORITY.json"]),runtime_total_bytes=8156017,remaining_input_bytes=8*1024**2-8156017,
          original_21_total_bytes=sum(map(len,original.values())),source_packet=pin(raw),
          original_independent_saved_join=joinpin)
except BaseException as e:
 R["primary"]=dict(type=type(e).__name__,message=str(e),traceback=traceback.format_exc())
if R.get("secondary"):R["passed"]=False
data=(json.dumps(R,sort_keys=True,indent=2)+"\n").encode()
fd=os.open(OUT/"STATIC_SAVED_JOIN.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
at=0
while at<len(data):
 n=os.write(fd,data[at:])
 if n<=0:raise OSError("join report write")
 at+=n
os.fsync(fd);os.close(fd)
if (OUT/"STATIC_SAVED_JOIN.json").read_bytes()!=data:raise ValueError("join report readback")
signal.alarm(0)
print(json.dumps(dict(passed=R["passed"],checks=R["checks"],primary=R["primary"],report=pin(data),
                     runtime_total_bytes=R.get("runtime_total_bytes")),sort_keys=True))
raise SystemExit(0 if R["passed"] else 1)

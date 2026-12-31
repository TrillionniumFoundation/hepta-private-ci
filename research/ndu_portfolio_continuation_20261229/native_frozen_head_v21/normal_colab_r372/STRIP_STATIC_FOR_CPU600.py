from pathlib import Path
import hashlib,json,os,stat,struct,subprocess,time,traceback,zipfile
os.umask(0o077)
ROOT=Path("/home/qian-qi/ndu_r372_native_head_build_282018_v1")
OUT=ROOT/"stripped_v2"
EXPECTED={"source/THEOREM_ZH.md":{"bytes":11385,"sha256":"64d83f853e71e4be635d23e12e10607a9d55ea78280c31486f9c02ee19f2c53e"},"source/IMPLEMENTATION_ZH.md":{"bytes":5738,"sha256":"86fc4b7ce5a669b340f33797fef8ebc3b6b1b9bda0ae17168a2764570c9330a4"},"source/HEAD_MENU.json":{"bytes":4101,"sha256":"d585a67877db3642ca7966d644492d51049ffccac71da87b52146a5fb3ecf155"},"source/README.md":{"bytes":2422,"sha256":"77a5b0e4ee021cdb49fc685674d3dd8847dea0f775a88dde750fa4839485d7f3"},"source/COMMIT_PLAN.md":{"bytes":1053,"sha256":"bbff5ddc87a6cb13e3d6dad545872d269498d2d4a53709a755d3509166d0481a"},"source/UPSTREAM_PINS.json":{"bytes":392,"sha256":"4f0eacedb9ea1238e45d221d7de93391ab4311a4509064034c1dd375cff4e920"},"source/head_math.py":{"bytes":6224,"sha256":"da2963466911f8050248b26fd79d51be5aeb54f71a0cc8fbff72d40fc5265e85"},"source/head_contract.py":{"bytes":5336,"sha256":"edb35a47dbe1123df6fc606404d187152ad64eb4bf8932b6a75417feb1bf23fc"},"source/head_certificate.py":{"bytes":6742,"sha256":"4e1adc6c4f9530fc6e20baf77cde5fca01da25780aa1718e1d71213157c6f117"},"source/head_negatives.py":{"bytes":2999,"sha256":"12b84f19787c00416288a81e8b3c74e1e388114aa2cd2340b2143174a03cd72a"},"source/capture.rs":{"bytes":4294,"sha256":"7ca3708252675605cde915aaafbf8e3f40b42ab6db64da697c651d5ff72555c4"},"source/run_head.py":{"bytes":19272,"sha256":"c556978ae181826a2c6b23329d215d9a38d164499e941492099c908489e1ec05"},"source/hcsn_qvi.rs":{"bytes":18313,"sha256":"dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28"},"source/OWNER_V2_ADDENDUM_ZH.md":{"bytes":2456,"sha256":"d193850d76d70d8d76ac7a569987db760928d9d892acc18203d19165434d14c8"},"source/OWNER_V21_ADDENDUM_ZH.md":{"bytes":2682,"sha256":"005c59e5c8d7452038f31cb5285b788c41a2e59a668fca4defd7a75911b702a6"},"source/SOURCE_PINS.json":{"bytes":2116,"sha256":"c1542381e12a33d57269227eb1c228d3f7b05c9d28340a1869101443f4e4c218"},"fixtures/trained_raw.hcsnq":{"bytes":1526,"sha256":"143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299"},"fixtures/development_inputs.bin":{"bytes":240715,"sha256":"ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6"},"fixtures/holdout16.golden":{"bytes":116400,"sha256":"e6d801736a500968ce56614589357055295d47011ea5cc9ec6c7beed1f13fb86"}}
ORIGINAL_RECEIPT={"bytes":12885,"sha256":"4f752a331c9ae918ed2e7f2b56fbdc215e5c75e7e4539e95efc75421c7352f58"}
ORIGINAL_BINARY={"bytes":5556496,"sha256":"5b350d3947db3c607dc9faf4352993db3176f15605d9db883d76be4bbfe2bae4"}
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def write(p,b):
 with p.open("xb") as f:
  if f.write(b)!=len(b):raise OSError("short write")
  f.flush();os.fsync(f.fileno())
 if p.read_bytes()!=b:raise OSError("readback")
def dump(p,j):write(p,(json.dumps(j,sort_keys=True,indent=2)+"\n").encode())
def regular(p):
 st=p.lstat()
 if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:raise ValueError("regular owned output")
 return p.read_bytes()
def compare_elf(before,after):
 if before[:16]!=after[:16] or before[:6]!=b"\x7fELF\x02\x01":raise ValueError("same ELF64 little endian")
 if before[16:40]!=after[16:40] or before[48:58]!=after[48:58]:raise ValueError("ELF ABI/entry/program header identity")
 off=struct.unpack_from("<Q",before,32)[0];size,count=struct.unpack_from("<HH",before,54)
 if size!=56 or count<1 or count>64:raise ValueError("bounded ELF program header")
 if before[off:off+size*count]!=after[off:off+size*count]:raise ValueError("program headers changed")
 loads=[]
 for i in range(count):
  typ,flags,pos,va,pa,n,m,align=struct.unpack_from("<IIQQQQQQ",before,off+i*size)
  if typ==3:raise ValueError("dynamic interpreter forbidden")
  if typ!=1:continue
  if pos+n>len(before) or pos+n>len(after):raise ValueError("LOAD bounds")
  x,y=bytearray(before[pos:pos+n]),bytearray(after[pos:pos+n])
  ignored=[]
  for lo,hi in ((40,48),(58,64)):
   if pos<=lo and hi<=pos+n:
    ignored.append({"offset":lo,"before":before[lo:hi].hex(),"after":after[lo:hi].hex()})
    x[lo-pos:hi-pos]=bytes(hi-lo);y[lo-pos:hi-pos]=bytes(hi-lo)
  if x!=y:raise ValueError("loaded bytes changed outside section-table metadata")
  loads.append({"offset":pos,"file_bytes":n,"virtual_address":va,"memory_bytes":m,"flags":flags,"masked_loaded_bytes_sha256":hashlib.sha256(x).hexdigest(),"section_metadata_fields":ignored})
 return loads
OUT.mkdir(mode=0o700)
rec={"schema":"hepta.native-head.external-build-with-strip.v2","passed":False,"errors":[],"candidate_executions":0,"model_forward_calls":0,"compiler_calls_this_postprocess":0,"strip_started":False,"strip_returncode":None}
try:
 oldrec=regular(ROOT/"BUILD_RECEIPT.json");before=regular(ROOT/"head_capture")
 if pin(oldrec)!=ORIGINAL_RECEIPT or pin(before)!=ORIGINAL_BINARY:raise ValueError("parent actual build")
 parent=json.loads(oldrec)
 if not parent["passed"] or parent["errors"] or parent["compiler_returncode"]!=0:raise ValueError("parent build failed")
 rec["source_before"]={n:pin(regular(ROOT/n)) for n in EXPECTED}
 if rec["source_before"]!=EXPECTED:raise ValueError("source before")
 strip=Path("/usr/bin/strip")
 rec["strip_tool_pin"]=pin(strip.read_bytes());rec["parent_build_receipt_pin"]=ORIGINAL_RECEIPT;rec["parent_binary_pin"]=ORIGINAL_BINARY
 rec["argv"]=[str(strip),"--strip-all","-o",str(OUT/"head_capture"),str(ROOT/"head_capture")]
 rec["strip_started"]=True
 run=subprocess.run(rec["argv"],capture_output=True,timeout=30,check=False)
 rec["strip_returncode"]=run.returncode;rec["stdout"]=run.stdout.decode();rec["stderr"]=run.stderr.decode()
 if run.returncode:raise RuntimeError("strip failed")
 after=regular(OUT/"head_capture")
 if len(after)>4*1024**2:raise ValueError("normal profile per-file cap")
 rec["load_segment_comparisons"]=compare_elf(before,after)
 rec["source_after"]={n:pin(regular(ROOT/n)) for n in EXPECTED};rec["source_unchanged"]=rec["source_before"]==rec["source_after"]==EXPECTED
 if not rec["source_unchanged"] or pin(regular(ROOT/"head_capture"))!=ORIGINAL_BINARY:raise ValueError("parent/source drift")
 rec.update(binary_pin=pin(after),compiler_returncode=parent["compiler_returncode"],compiler_execution_scope="unchanged original parent build, zero new compiler executions",statically_linked_no_interpreter=True,passed=True)
except BaseException as e:
 rec["errors"].append({"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()})
dump(OUT/"BUILD_RECEIPT.json",rec)
if not rec["passed"]:
 print(json.dumps({"status":"STRIP_FAILED_NO_NATIVE_EXECUTION","receipt_pin":pin((OUT/"BUILD_RECEIPT.json").read_bytes()),"errors":rec["errors"]}),flush=True);raise SystemExit(1)
members=dict(EXPECTED)
for n in ("head_capture","BUILD_RECEIPT.json"):members[n]=pin((OUT/n).read_bytes())
archive=OUT/"native_head_v21_inputs.private.zip"
with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for n,ex in sorted(members.items()):
  b=((OUT if n in ("head_capture","BUILD_RECEIPT.json") else ROOT)/n).read_bytes()
  if pin(b)!=ex:raise ValueError("package input")
  info=zipfile.ZipInfo(n,(2020,1,1,0,0,0));info.create_system=3;info.external_attr=(stat.S_IFREG|(0o700 if n=="head_capture" else 0o600))<<16;info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
with zipfile.ZipFile(archive) as z:
 for n,ex in members.items():
  if pin(z.read(n))!=ex:raise ValueError("package readback")
summary={"status":"STRIPPED_STATIC_BUILD_COMPLETE_NO_NATIVE_EXECUTION","archive_path":str(archive),"archive_pin":pin(archive.read_bytes()),"members":members,"parent_build_receipt_pin":ORIGINAL_RECEIPT,"receipt_pin":pin((OUT/"BUILD_RECEIPT.json").read_bytes()),"native_model_calls":0,"compiler_calls_this_postprocess":0,"strip_returncode":0}
dump(OUT/"BUILD_PACKAGE.json",summary)
print(json.dumps(summary,sort_keys=True),flush=True)

#!/usr/bin/env python3
"""Qualify the native Q12 kernel against the retained original Rust method."""

import argparse
import concurrent.futures
import ctypes
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
import traceback

from memory_cell_q12_original import ROOT, build_original, require, save, sha
from memory_cell_q12_cases import corpus, frame, i16bytes

INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def jwrite(path, data):
    save(path, (json.dumps(data, indent=2, sort_keys=True) + "\n").encode())


def guarded(raw,salt):
 raw=bytes(raw)
 lead=17+salt%7
 buffer=(ctypes.c_ubyte*(lead+len(raw)+19))()
 ctypes.memset(ctypes.addressof(buffer),0xa7,len(buffer))
 if raw:ctypes.memmove(ctypes.addressof(buffer)+lead,raw,len(raw))
 return buffer,ctypes.c_void_p(ctypes.addressof(buffer)+lead),lead
def native_call(fn,source,workspace,prefix_size,output_size,expected=None,salt=0,used_workspace=None):
 sb,sp,sl=guarded(source,salt);wb,wp,wl=guarded(workspace,salt+1)
 original_output=b"\xb3"*output_size;ob,op,ol=guarded(original_output,salt+2)
 before_source=bytes(sb)
 value=fn(sp,len(source),op,output_size,wp,len(workspace))
 assert 0<=value<=0xffffffff,("return upper bits",value)
 assert bytes(sb)==before_source,"source/guard changed"
 for buf,lead,size in ((wb,wl,len(workspace)),(ob,ol,output_size)):
  assert bytes(buf[:lead])==b"\xa7"*lead and bytes(buf[lead+size:])==b"\xa7"*19,"buffer guard changed"
 after_w=bytes(wb[wl:wl+len(workspace)]);after_o=bytes(ob[ol:ol+output_size])
 if expected is not None:assert value==expected,("return code",value,expected)
 if value>=0xfffffffe:
  assert after_w==workspace and after_o==original_output,"rejected call changed buffers"
 else:
  assert value<=output_size and after_w[:prefix_size]==workspace[:prefix_size],"input prefix changed"
  assert after_o[value:]==original_output[value:],"output unused tail changed"
  if used_workspace is not None:assert after_w[used_workspace:]==workspace[used_workspace:],"workspace unused tail changed"
 return value,after_o[:value] if value<0xfffffffe else b"",after_w
def frozen_oracle(rows, work, report):
 raw=bytearray(struct.pack("<I",len(rows)))
 for row in rows:
  raw.extend(struct.pack("<5I",row["n"],row["h"],row["b"],len(row["features"]),len(row["weights"])))
  raw.extend(i16bytes(row["features"]));raw.extend(i16bytes(row["weights"]))
 save(work/"oracle-input.bin",raw)
 binary,inputs=build_original(work/"oracle",report)
 r=subprocess.run([str(binary)],input=raw,capture_output=True,timeout=60)
 save(work/"oracle-output.bin",r.stdout);save(work/"oracle.stderr",r.stderr)
 assert r.returncode==0,r.stderr.decode(errors="replace")
 parsed=[];at=0
 for row in rows:
  status,value,bits=struct.unpack_from("<3I",r.stdout,at);at+=12
  logits=struct.unpack_from("<"+"q"*bits,r.stdout,at);at+=8*bits
  assert status in (0,1) and bits==(row["b"] if status==0 else 0)
  parsed.append((status,value,logits))
 assert at==len(r.stdout)
 return parsed,{"input_sha256":digest(raw),"output_sha256":digest(r.stdout)},inputs
def run_raw(work, library, symbol, report):
 start=time.monotonic()
 bound={str(path):sha(path) for path in (
  Path(__file__).resolve(),Path(__file__).with_name("memory_cell_q12_cases.py"))}
 rows=corpus();expected,oracle,original_inputs=frozen_oracle(rows,work,report)
 jwrite(work/"case-inventory.json",[{"name":r["name"],"n":r["n"],"h":r["h"],"b":r["b"],"features":r["features"],"weights_sha256":digest(i16bytes(r["weights"]))} for r in rows])
 handle=ctypes.CDLL(str(library));fn=getattr(handle,symbol)
 fn.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,ctypes.c_size_t];fn.restype=ctypes.c_uint64
 actual=bytearray();native_calls=0;valid=[]
 for i,(row,(status,value,logits)) in enumerate(zip(rows,expected)):
  source,workspace,prefix,osize=frame(row)
  code,payload,after_w=native_call(fn,source,workspace+b"\x6b"*13,prefix,osize+11,0xffffffff if status else osize,i,len(workspace))
  native_calls+=1
  if status:
   actual.extend(struct.pack("<3I",1,0,0))
  else:
   version,bits,native_value,reserved=struct.unpack_from("<4Q",payload)
   native_logits=struct.unpack_from("<"+"q"*bits,payload,32)
   assert (version,bits,native_value,reserved,native_logits)==(1,row["b"],value,0,logits),row["name"]
   scratch=struct.unpack_from("<"+"Q"*(row["h"]+1),after_w,prefix)
   assert scratch[-1]==4096 and all(x<=4096 or 61440<=x<=65535 for x in scratch)
   actual.extend(struct.pack("<3I",0,native_value,bits));actual.extend(struct.pack("<"+"q"*bits,*native_logits))
   valid.append((row,(value,logits)))
  if i%25==0:print("differential",i,row["name"],flush=True)
 assert bytes(actual)==(work/"oracle-output.bin").read_bytes(),"native output differs from original Rust"
 save(work/"native-output.bin",actual)
 boundary=[];base=next(row for row in rows if row["name"]=="boundary-base")
 source,workspace,prefix,osize=frame(base)
 def rejected(name,s,w,o,code):
  nonlocal native_calls
  native_call(fn,s,w,min(prefix,len(w)),o,code,native_calls)
  native_calls+=1;boundary.append({"name":name,"source_bytes":len(s),"workspace_bytes":len(w),"output_bytes":o,"expected_code":code,"source_sha256":digest(s),"workspace_sha256":digest(w)})
 for cut in range(prefix):rejected("input-prefix-cut-"+str(cut),source,workspace[:cut],osize,0xffffffff)
 for cut in range(prefix,len(workspace)):rejected("scratch-cut-"+str(cut),source,workspace[:cut],osize,0xfffffffe)
 for cut in range(osize):rejected("output-cut-"+str(cut),source,workspace,cut,0xfffffffe)
 for cut in range(len(source)):rejected("first-matrix-cut-"+str(cut),source[:cut],workspace,osize,0xffffffff)
 rejected("first-matrix-extra-byte",source+b"\0",workspace,osize,0xffffffff)
 changes={0:(0,2,2**64-1),1:(0,513,2**64-1),2:(0,1025,2**64-1),3:(0,33,2**64-1),4:(0,5,7,2**64-1),5:(0,15,17,2**64-1),6:(1,2**64-1),7:(0,4095,4097,2**64-1),8:(4097,61439,65536,2**64-1),9:(4097,61439,65536,2**64-1),10:(65536,2**64-1),12:(65536,2**64-1),13:(65536,2**64-1),28:(65536,2**64-1)}
 for index,values in changes.items():
  for value in values:
   changed=bytearray(workspace);struct.pack_into("<Q",changed,index*8,value)
   rejected("word-"+str(index)+"-"+str(value),source,changed,osize,0xffffffff)
 jwrite(work/"boundary-cases.json",boundary)
 def concurrent_case(i):
  row,(value,logits)=valid[20+i%(len(valid)-20)]
  s,w,p,o=frame(row);code,payload,_=native_call(fn,s,w,p,o,o,i,len(w))
  assert struct.unpack_from("<4Q",payload)==(1,row["b"],value,0)
  assert struct.unpack_from("<"+"q"*row["b"],payload,32)==logits
  return digest(payload)
 with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
  concurrent_outputs=list(pool.map(concurrent_case,range(256)))
 native_calls+=len(concurrent_outputs)
 inputs={**bound,**original_inputs}
 require(all(sha(path)==want for path,want in inputs.items()),
         "original sources, harness, compiler or oracle changed")
 require((len(rows),len(boundary),len(concurrent_outputs),native_calls)==(151,415,256,822),
         "complete Memory Cell corpus inventory differs")
 report.update(original_cases=len(rows),native_calls=native_calls,
  boundary_cases=len(boundary),concurrent_calls=len(concurrent_outputs),
  oracle=oracle,native_output_sha256=digest(actual),
  maximum_dimensions=[512,1024,32],maximum_source_bytes=1048576,
  each_buffer_capacity_limit_preserved=1048576,
  source_and_input_prefix_unchanged=True,
  rejects_leave_both_mutable_buffers_unchanged=True,
  guards_and_unused_tails_unchanged=True,
  elapsed_seconds=time.monotonic()-start)
 return inputs


def run(args):
 report_path=args.report.resolve()
 require(not report_path.exists(),"Memory Cell ABI report already exists")
 work=report_path.parent/(report_path.stem+"-work")
 work.mkdir(parents=True,exist_ok=False)
 report={"schema":"codex.hia.memory-cell-q12-abi.v1","passed":False,
  "production_admission":False,"original_cases":0,"native_calls":0,
  "failed":0,"skipped":0,"whole_product_qualified":False,
  "scope":"Pure Q12 forward kernel with original rounding, clipping, bit order and dimension limits. Complete typed artifact, manifest, request, resource and journal behavior requires both full consumer profiles."}
 try:
  require(__debug__,"the ABI gate must run with Python assertions enabled")
  source=ROOT/"hia/memory_cell_q12.hepta"
  if args.library_dir is not None:
   from test_network_host_abi import native_inputs, recheck_inputs
   directory=args.library_dir.resolve()
   native_inputs(directory/"network_host.so",ROOT/"hia/network_host.hepta",
                 args.build_profile,report)
   library=directory/"libcodex_hia_memory_cell_q12.so"
   build=json.loads((directory/"build.json").read_bytes())
   component=build["modules"]["memory_cell_q12"]
   require(component["source_sha256"]==sha(source),"Memory Cell source differs from build")
   require(component["codex_link_abi"]["library_sha256"]==sha(library),
           "Memory Cell library differs from build")
   symbol="codex_hia_memory_cell_q12"
   report["production_admission"]=True
  else:
   library,symbol=args.development_library.resolve(),args.development_symbol
   directory=library.parent
   report["development_scope"]="Isolated kernel without complete locked build admission."
  archive=directory/"libcodex_hia_memory_cell_q12.a"
  if args.library_dir is not None:
   require(component["codex_link_abi"]["archive_sha256"]==sha(archive),
           "Memory Cell static archive differs from build")
  bound={str(path):sha(path) for path in (source,library,archive,Path(__file__).resolve())}
  report["source_and_library"]=bound
  inputs=run_raw(work,library,symbol,report)
  require(all(sha(path)==want for path,want in {**bound,**inputs}.items()),
          "Memory Cell source, harness, executable or native bytes changed")
  if args.library_dir is not None:
   require(recheck_inputs(report),"complete native build inputs changed")
  report["passed"]=True
 except Exception:
  report["failed"]+=1
  report["error"]=traceback.format_exc()
 jwrite(report_path,report)
 print(json.dumps({"passed":report["passed"],"native_calls":report["native_calls"],
                   "original_cases":report["original_cases"]}),flush=True)
 return 0 if report["passed"] else 1


def protected_run(args):
 report_path=args.report.resolve()
 require(not report_path.exists(),"Memory Cell ABI report already exists")
 report_path.parent.mkdir(parents=True,exist_ok=True)
 stdout_path=report_path.with_suffix(".worker.stdout")
 stderr_path=report_path.with_suffix(".worker.stderr")
 command=[sys.executable,"-B",str(Path(__file__).resolve()),*sys.argv[1:],"--worker"]
 result=None
 failure=None
 try:
  with stdout_path.open("xb") as stdout,stderr_path.open("xb") as stderr:
   result=subprocess.run(command,stdout=stdout,stderr=stderr,timeout=180)
   stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
 except Exception:
  failure=traceback.format_exc()
 report=json.loads(report_path.read_bytes()) if report_path.exists() else {
  "schema":"codex.hia.memory-cell-q12-abi.v1","passed":False,"failed":1,
  "skipped":0,"whole_product_qualified":False}
 report["protected_worker"]={"timeout_seconds":180,
  "returncode":None if result is None else result.returncode,
  "stdout":{"path":str(stdout_path),"sha256":sha(stdout_path)},
  "stderr":{"path":str(stderr_path),"sha256":sha(stderr_path)}}
 if failure or result is None or result.returncode!=0:
  report["passed"]=False
  report["failed"]=max(1,report.get("failed",0))
  report["worker_failure"]=failure or "native ABI worker returned failure"
 temporary=report_path.with_suffix(".report-new")
 jwrite(temporary,report)
 os.replace(temporary,report_path)
 descriptor=os.open(report_path.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(descriptor)
 finally:os.close(descriptor)
 print(json.dumps(report,indent=2,sort_keys=True))
 return 0 if report["passed"] else 1


if __name__=="__main__":
 parser=argparse.ArgumentParser(description=__doc__)
 group=parser.add_mutually_exclusive_group(required=True)
 group.add_argument("--library-dir",type=Path)
 group.add_argument("--development-library",type=Path)
 parser.add_argument("--development-symbol",default="f0")
 parser.add_argument("--build-profile",default="current-locked")
 parser.add_argument("--report",type=Path,required=True)
 parser.add_argument("--worker",action="store_true",help=argparse.SUPPRESS)
 args=parser.parse_args()
 raise SystemExit(run(args) if args.worker else protected_run(args))

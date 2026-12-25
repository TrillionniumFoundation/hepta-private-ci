"""Byte/AST/runtime metadata only. Never imports candidate or fixture modules."""
import ast, base64, csv, difflib, email.parser, encodings.ascii, encodings.idna
import encodings.latin_1, encodings.utf_8, gzip, hashlib, importlib.metadata, io, json
import os, pathlib, re, shutil, signal, ssl, stat, struct, sys, tarfile, time
import traceback, types, urllib.parse, urllib.request, zipfile, zlib
from pathlib import Path
R=Path("/home/qian-qi/.cache/ndu-omni-jieba-source-282018167c22-v1")
P=Path("/home/qian-qi/.cache/ndu-omni-fulltext-282018167c22-record-window-v1/stage_v1/source")
O=Path("/home/qian-qi/.cache/ndu-jieba-official-sdist-design-282018167c22-v1")
C=R/"candidate_v1"; V=R/"review_v1"; M=R/"preparation_v1"/"metadata_v1"
M.mkdir(exist_ok=False)
def req(ok,code):
 if not ok:raise ValueError(code)
def identity(p):
 p=Path(p);a=p.lstat()
 req(stat.S_ISREG(a.st_mode) and a.st_nlink==1,"ordinary_single_link_metadata_input")
 raw=p.read_bytes();b=p.lstat()
 req((a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),"stable_input")
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def put(p,v):
 raw=(json.dumps(v,sort_keys=True,separators=(",",":"))+"\n").encode()
 with p.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return identity(p)
def copy(src,dst):
 dst.parent.mkdir(parents=True,exist_ok=True)
 with dst.open("xb") as f:f.write(src.read_bytes());f.flush();os.fsync(f.fileno())
 req(identity(src)==identity(dst),"exact_snapshot_copy")
def methods(tree):
 result={}
 for node in tree.body:
  if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):result[node.name]=ast.dump(node,include_attributes=False)
  elif isinstance(node,ast.ClassDef):
   for f in node.body:
    if isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)):result[node.name+"."+f.name]=ast.dump(f,include_attributes=False)
 return result
freeze=identity(P/"SOURCE_FREEZE.json")
req(freeze=={"bytes":6070,"sha256":"ca3668375d4cdb2190039efa7752da802896d4bfb78461e076973e9f2a62fef1"},"fixed_parent_freeze")
old=json.loads((P/"SOURCE_FREEZE.json").read_bytes())
parent_before={n:identity(P/n) for n in old["sources"]}
req(parent_before==old["sources"],"all_21_parent_source_identities")
archive=O/"jieba-0.42.1.tar.gz"
archive_id=identity(archive)
req(archive_id=={"bytes":19214172,"sha256":"055ca12f62674fafed09427f176506079bc135638a14e23e25be909131928db2"},"fixed_official_source_archive")
runtime_paths={str(Path(sys.executable).resolve(strict=True))}
for name,module in list(sys.modules.items()):
 filename=vars(module).get("__file__") if module is not None else None
 if filename and name!="__main__":runtime_paths.add(str(Path(filename).resolve(strict=True)))
for line in Path("/proc/self/maps").read_text().splitlines():
 parts=line.split(maxsplit=5)
 if len(parts)==6 and parts[5].startswith("/"):
  req(not parts[5].endswith(" (deleted)"),"no_deleted_runtime_map")
  runtime_paths.add(str(Path(parts[5]).resolve(strict=True)))
runtime={p:identity(p) for p in sorted(runtime_paths)}
req(list(sys.version_info[:3])==[3,14,4] and len(runtime)<=256,"fixed_qualification_runtime_scope")
names=["source/official_wheels.py","source/loaded_closure.py","source/torch_overlay.py",
       "qualification/fixtures.py","qualification/check_jieba.py","qualification/RUNNER.py",
       "PROTOCOL_ZH.md","qualification/PROTOCOL.md"]
source={n:identity(C/n) for n in names};trees={}
for n in names:
 if n.endswith(".py"):trees[n]=ast.parse((C/n).read_text(),filename=n)
req(source["source/torch_overlay.py"]==parent_before["torch_overlay.py"],"unchanged_parent_reference")
plan=next(n.value for n in trees["qualification/check_jieba.py"].body if isinstance(n,ast.Assign) and
          any(isinstance(t,ast.Name) and t.id=="PLAN" for t in n.targets))
plan=ast.literal_eval(plan)
req(plan["cases"]==36 and plan["accept"]==4 and plan["reject"]==32,"literal_fixed_plan")
deltas={};patches=[]
for name,allowed in [("official_wheels.py",{"OfficialWheels.record"}),("loaded_closure.py",{"LoadedClosure.distribution","LoadedClosure.close"})]:
 a=(P/name).read_text();b=(C/"source"/name).read_text()
 old_methods=methods(ast.parse(a));new_methods=methods(ast.parse(b))
 changed=[n for n,v in old_methods.items() if new_methods.get(n)!=v]
 req(set(changed)==allowed,"minimal_existing_methods:"+name)
 copy(P/name,V/("parent_"+name))
 patch="".join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile="parent/"+name,tofile="candidate/"+name))
 with (V/(name+".patch")).open("x") as f:f.write(patch)
 patches.append(patch)
 deltas[name]={"changed_existing_methods":changed,"unchanged_existing_methods":sorted(set(old_methods)-set(changed)),
               "added_methods":sorted(set(new_methods)-set(old_methods))}
with (V/"FULL_PROFILE.patch").open("x") as f:f.write("".join(patches))
# Inspect original tar header bytes only; this does not call the candidate parser.
d=zlib.decompressobj(31);tar=d.decompress(archive.read_bytes(),(48<<20)+1)
req(d.eof and not d.unused_data and not d.unconsumed_tail and len(tar)==38400000,"saved_gzip_extent")
offset=0;count=0
while tar[offset:offset+512]!=bytes(512):
 h=tar[offset:offset+512];req(not any(h[345:512]) and not any(h[157:257]),"actual_tar_fixed_header_fields")
 size=int(h[124:136].rstrip(b"\0 "),8);offset+=512+((size+511)//512)*512;count+=1
req(count==84 and not any(tar[offset:]),"actual_tar_header_metadata")
binding={"schema":"hepta.omni.jieba-source.bindings.v1","sources":source,
 "runtime":{"version":list(sys.version_info[:3]),"executable":str(Path(sys.executable).resolve()),"files":runtime,
            "scope":"actual selected stdlib modules and native mappings; checked again after qualification"},
 "archive":{"path":str(archive),"identity":archive_id},"parent_publication":"15bf5babd950817f8f1ed50c923aa0bab1d138ea",
 "parent_freeze":freeze,"parent_sources":parent_before,"plan":plan,
 "locations":{"output":str(R/"qualification_run_v1"),"cache":str(R/"qualification_cache_v1")},
 "resource":{"h_seconds":120,"internal_seconds":100,"memory_bytes":536870912,"cpu_percent":100,"output_bytes":67108864}}
binding_id=put(C/"SOURCE_BINDINGS.json",binding)
req(parent_before=={n:identity(P/n) for n in old["sources"]} and archive_id==identity(archive),"originals_unchanged")
req(source=={n:identity(C/n) for n in names} and runtime=={p:identity(p) for p in runtime},"candidate_runtime_unchanged")
readback={**source,"SOURCE_BINDINGS.json":binding_id}
put(V/"CANDIDATE_MANIFEST.json",{"files":readback,"all_python_ast":len(trees),"candidate_imports":0,
                              "qualification_runs":0,"model_operations":0})
put(V/"STATIC_DELTA.json",deltas)
put(M/"RESULT.json",{"passed":True,"parent_sources":21,"candidate_python_ast":len(trees),
 "candidate_files":9,"runtime_files":len(runtime),"bindings":binding_id,"no_candidate_import":True,
 "no_qualification_or_model":True,"originals_unchanged":True})
put(M/"MANIFEST.json",{p.name:identity(p) for p in sorted(M.iterdir()) if p.is_file()})
print(json.dumps({"passed":True,"python_ast":len(trees),"runtime_files":len(runtime),"bindings":binding_id},separators=(",",":")),flush=True)

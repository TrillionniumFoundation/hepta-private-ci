"""Metadata only: immutable sources, original ASTs, runtime files; no numerical imports."""
from pathlib import Path
import ast,base64,hashlib,importlib.metadata,importlib.util,json,os,platform,sys,sysconfig,time
START=time.monotonic()
def need(v,message):
    if not v:raise ValueError(message)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canon(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def desc(path,role):
    path=Path(path);need(path.is_file() and not path.is_symlink() and path.resolve()==path,"regular resolved file")
    before=path.stat();h=hashlib.sha256();size=0
    with path.open("rb") as stream:
        while block:=stream.read(1048576):h.update(block);size+=len(block)
    after=path.stat()
    need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"file changed while hashing")
    return {"path":str(path),"bytes":size,"sha256":h.hexdigest(),"role":role}
def write(path,obj):
    raw=canon(obj)
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    need(path.read_bytes()==raw,"metadata raw readback")
    return {"bytes":len(raw),"sha256":sha(raw)}
def function_ast(tree,name):
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name]
    need(len(nodes)==1,"unique frozen function:"+name)
    return ast.dump(nodes[0],include_attributes=False)
def main():
    need(len(sys.argv)==3,"prepare.py SOURCE_ROOT NEW_WORK_ROOT")
    src=Path(sys.argv[1]).resolve(strict=True);work=Path(sys.argv[2]).resolve()
    need(src.is_dir() and src!=work and src not in work.parents and work not in src.parents,"separate source/work roots")
    need(not work.exists(),"exclusive new metadata work directory")
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and sys.flags.optimize==0,"isolated no-bytecode assertions active")
    source_manifest=json.loads((src/"SOURCE_MANIFEST.json").read_bytes())
    need(source_manifest["schema"]=="hepta.continuous-prior-quality.source-manifest.v1","source manifest schema")
    items={};compiled=[]
    for p in sorted(src.rglob("*")):
        need(not p.is_symlink(),"no source symlinks")
        if p.is_file():
            name=p.relative_to(src).as_posix()
            need(p.suffix in (".py",".json",".md",".npz"),"bounded source file types")
            d=desc(p,"frozen_source");items[name]={"bytes":d["bytes"],"sha256":d["sha256"]}
            if p.suffix==".py":compile(p.read_bytes(),str(p),"exec");compiled.append(name)
    need({k:v for k,v in items.items() if k!="SOURCE_MANIFEST.json"}==source_manifest["files"],"complete exact immutable source package")
    need(sum(v["bytes"] for v in items.values())<=1048576,"source package byte bound")
    protocol=json.loads((src/"PROTOCOL.json").read_bytes())
    need(protocol["design"]["flows"]==64 and protocol["design"]["independent_units"]==32 and protocol["methods"]==["continuous_uniform_prior","rho_1_128","rho_0","prior_edit","last_observation","oracle"],"fixed scientific design")
    seed_review=json.loads((src/"SEED_IDENTITY_REVIEW.json").read_bytes())
    need(seed_review["bounded_disjoint_review_pass"] is True and seed_review["new_seed_base"]==protocol["design"]["seed_base"],"fixed new-seed bounded metadata review")
    frozen=ast.parse((src/"frozen_oracles.py").read_bytes())
    derivation={}
    for original,names in (("provenance/diagnostic_contract.py",("oracle_step",)),("provenance/verify_diagnostic.py",("decode","reference_step","integer_oracle"))):
        tree=ast.parse((src/original).read_bytes())
        for name in names:
            expected=function_ast(tree,name);actual=function_ast(frozen,name)
            need(expected==actual,"unchanged original oracle function AST:"+name)
            derivation[name]=sha(expected.encode())
    borrowed=ast.parse((src/"provenance/ray_supervise_analysis_once.py").read_bytes())
    owned=ast.parse((src/"owned_group.py").read_bytes())
    for name in ("observe","exited","cleanup_owned"):
        expected=function_ast(borrowed,name);actual=function_ast(owned,name)
        need(expected==actual,"unchanged qualified lifecycle AST:"+name);derivation[name]=sha(expected.encode())
    hints=json.loads((src/"ENVIRONMENT_REQUIREMENTS.json").read_bytes())
    need(sys.version==hints["python"] and sys.executable==hints["executable"] and sys.path==hints["sys_path"],"existing qualified interpreter path/version")
    runtime={}
    def add(path,role):
        path=Path(path).resolve(strict=True)
        if str(path) not in runtime:runtime[str(path)]=desc(path,role)
        need(len(runtime)<=6000 and sum(x["bytes"] for x in runtime.values())<=268435456,"runtime metadata bounds")
        return runtime[str(path)]
    executable=add(sys.executable,"interpreter")
    need(executable["sha256"]==hints["executable_sha256"],"interpreter bytes")
    for expected in hints["numpy_key_files"]:
        actual=add(expected["path"],"previously-qualified-numpy-key-file")
        need(actual["bytes"]==expected["bytes"] and actual["sha256"]==expected["sha256"],"unchanged existing NumPy key file")
    distribution=importlib.metadata.distribution("numpy")
    need(distribution.version==hints["numpy_version"] and str(Path(distribution.locate_file("")).resolve())==hints["numpy_distribution_root"],"NumPy metadata identity")
    numpy_files=distribution.files
    need(numpy_files is not None and 0<len(numpy_files)<=2000,"bounded NumPy installed RECORD")
    record_checks=0
    for relative in numpy_files:
        p=Path(distribution.locate_file(relative)).resolve(strict=True)
        need(Path(hints["environment_root"])==p or Path(hints["environment_root"]) in p.parents,"NumPy file stays within installed environment")
        actual=add(p,"installed-numpy-record-member")
        if relative.hash is not None:
            need(relative.hash.mode=="sha256","official RECORD hash algorithm")
            want=base64.urlsafe_b64decode(relative.hash.value+"="*((-len(relative.hash.value))%4)).hex()
            need(actual["sha256"]==want,"installed NumPy RECORD member hash")
            record_checks+=1
    spec=importlib.util.find_spec("numpy")
    need(spec is not None and spec.origin and str(Path(spec.origin).resolve()) in runtime,"NumPy import origin")
    stdlib=Path(sysconfig.get_path("stdlib")).resolve(strict=True)
    need(str(stdlib)==hints["stdlib"],"fixed standard library root")
    for directory,dirs,files in os.walk(stdlib):
        dirs[:]=sorted(x for x in dirs if x not in ("dist-packages","site-packages","test","tests","idlelib","tkinter","turtledemo","ensurepip"))
        for name in sorted(files):
            if name.endswith((".py",".pyc",".so")):add(Path(directory)/name,"bounded-stdlib-code")
    for path in sys.path:
        p=Path(path)
        if p.is_file() and p.suffix==".zip":add(p,"python-path-zip")
    for line in Path("/proc/self/maps").read_text().splitlines():
        fields=line.split()
        if fields and fields[-1].startswith("/"):
            p=Path(fields[-1])
            if p.is_file():add(p,"metadata-process-mapped-runtime")
    # This is an exact code-file inventory of the named runtime scope, not a full OS image.
    need("numpy" not in sys.modules and "torch" not in sys.modules,"no numerical import during preparation")
    disk=os.statvfs(work.parent);free=disk.f_bavail*disk.f_frsize
    need(free>=protocol["resources"]["required_free_disk_bytes"],"future output storage admission")
    env={"python":sys.version,"executable":sys.executable,"resolved_executable":str(Path(sys.executable).resolve()),"executable_sha256":executable["sha256"],"pythonpath":"","sys_path":sys.path,"platform":platform.platform(),"numpy_version_metadata_only":distribution.version,"numpy_imported":False,"torch_imported":False,"scope":"All source files, installed NumPy RECORD members, bounded stdlib code excluding unused GUI/tests/site packages, current metadata mapped runtime. No whole OS image or universal read guard claim."}
    source_files=[{"path":str(src/k),"bytes":v["bytes"],"sha256":v["sha256"],"role":"frozen_source"} for k,v in sorted(items.items())]
    runtime_files=[runtime[k] for k in sorted(runtime)]
    bound=source_files+runtime_files
    need(len({d["path"] for d in bound})==len(bound),"unique resolved bound paths")
    freeze={"schema":"hepta.continuous-prior-quality.source-runtime-freeze.v1","source_root":str(src),"work_root":str(work),"sources":items,"protocol_sha256":items["PROTOCOL.json"]["sha256"],"source_manifest_sha256":items["SOURCE_MANIFEST.json"]["sha256"],"bound_files":bound,"runtime_files":runtime_files,"environment":env,"python_version":sys.version,"numpy_version":distribution.version,"derived_function_AST_sha256":derivation,"compiled_files":compiled,"numpy_record_hashes_checked":record_checks,"available_output_bytes_at_prepare":free,"numeric_imports":0,"scientific_calls":0,"prepared_only_not_scientific_authorization":True}
    work.mkdir(mode=0o700)
    receipt=write(work/"SOURCE_FREEZE.json",freeze)
    observation={"schema":"hepta.continuous-prior-quality.prepared.v1","status":"METADATA_PREPARED_NO_SCIENCE","source_freeze":receipt,"source_freeze_path":str(work/"SOURCE_FREEZE.json"),"source_files":len(source_files),"runtime_files":len(runtime_files),"bound_files":len(bound),"compiled_files":len(compiled),"derived_function_count":len(derivation),"numpy_imported":False,"torch_imported":False,"scientific_calls":0,"metadata_wall_seconds":time.monotonic()-START,"freeze_is_not_scientific_authorization":True}
    write(work/"PREPARATION.json",observation)
    print(json.dumps(observation,sort_keys=True,allow_nan=False),flush=True)
if __name__=="__main__":main()

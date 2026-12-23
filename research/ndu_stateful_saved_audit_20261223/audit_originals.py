"""Bounded read-only originals and create-only audit evidence, stdlib only."""
import hashlib
import io
import json
import os
from pathlib import Path,PurePosixPath
import stat
import traceback
import zipfile
from audit_words import need,fields,same,parse,sha,digest,canonical

MAX_FILE=4194304
MAX_ARCHIVE=100663296
MAX_RAW=240*1048576
MAX_FILES=4096


def identity(raw):
    return {"bytes":len(raw),"sha256":sha(raw)}


def relative(name):
    need(type(name) is str and 0<len(name.encode("utf8"))<=512
         and "\\" not in name and "\0" not in name,"Bounded relative name")
    p=PurePosixPath(name)
    need(not p.is_absolute() and ".." not in p.parts and "." not in p.parts
         and p.as_posix()==name,"Canonical relative name")
    return name


def stamp(s):
    return {k:getattr(s,k) for k in
            ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")}


def read_stable(path,cap):
    path=Path(path)
    need(path.is_absolute() and not any(p.is_symlink() for p in (path,*path.parents)),
         "Canonical original with no symlink components")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,
             "Bounded single-link regular original")
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    need(stamp(a)==stamp(b)==stamp(path.lstat()) and len(raw)==a.st_size,"Original stable during read")
    return raw,stamp(b)


class OriginalArchive:
    """Hash every complete member before any scientific semantic read."""
    def __init__(self,raw,expected):
        same(identity(raw),expected,"Externally pinned complete original archive")
        need(0<len(raw)<=MAX_ARCHIVE,"Native complete archive cap")
        self.raw=raw;self.z=zipfile.ZipFile(io.BytesIO(raw));self.index={};total=0
        infos=self.z.infolist()
        need(0<len(infos)<=MAX_FILES and len({i.filename for i in infos})==len(infos),
             "Complete unique bounded original namespace")
        for i in infos:
            relative(i.filename)
            need(not i.is_dir() and not i.flag_bits&1
                 and i.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)
                 and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG)
                 and 0<=i.file_size<=MAX_FILE,"Regular complete original member")
            total+=i.file_size
            need(total<=MAX_RAW,"Finite complete uncompressed bound")
            b=self.z.read(i)
            need(len(b)==i.file_size,"Every complete extent/CRC")
            self.index[i.filename]=identity(b)
        need(self.z.testzip() is None,"All original CRCs")
        self.names=frozenset(self.index);self.accesses=[]
        manifest=parse(self.read("FILE_MANIFEST.json"))
        fields(manifest,("schema","files"),"Exact complete original manifest")
        same(manifest["schema"],"stateful-joint-complete-original-files-v1","New original namespace schema")
        same(manifest["files"],{n:d for n,d in self.index.items() if n!="FILE_MANIFEST.json"},
             "All original files exactly accounted, no missing or extra file")
        self.raw_bytes=total

    def read(self,name):
        relative(name);need(name in self.index,"Named original exists")
        raw=self.z.read(name)
        same(identity(raw),self.index[name],"Repeated original bytes")
        self.accesses.append(name)
        return raw

    def json(self,name):
        return parse(self.read(name))

    def view(self,prefix):
        return ArchiveView(self,prefix)


class ArchiveView:
    def __init__(self,archive,prefix):
        relative(prefix)
        self.archive=archive;self.prefix=prefix+"/"
        self.names=frozenset(n[len(self.prefix):] for n in archive.names if n.startswith(self.prefix))
    def read(self,name):
        relative(name)
        need(name in self.names,"Exact scientific original member")
        return self.archive.read(self.prefix+name)
    def json(self,name):
        return parse(self.read(name))


class Evidence:
    """New bounded files only; a terminal is valid only with actual exit0."""
    def __init__(self,root,forbidden):
        self.root=Path(root)
        need(self.root.is_absolute() and self.root.parent.resolve()==self.root.parent
             and not self.root.exists() and not self.root.is_symlink(),"Fresh canonical evidence directory")
        for path in forbidden:
            path=Path(path).resolve()
            need(self.root!=path and self.root not in path.parents
                 and not self.root.is_relative_to(path if path.is_dir() else path.parent),
                 "Evidence directory cannot alter or contain original/source namespaces")
        self.root.mkdir(mode=0o700);self.files={};self.intentions=[];self.bytes=0

    def put(self,name,raw):
        relative(name)
        need(name not in self.files and type(raw) is bytes and len(raw)<=MAX_FILE
             and len(self.intentions)<96 and self.bytes+len(raw)<=16*1048576,"Complete bounded new audit record")
        self.intentions.append({"name":name,**identity(raw)})
        p=self.root/name
        p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"wb") as f:
            need(f.write(raw)==len(raw),"Full evidence write")
            f.flush();os.fsync(f.fileno())
        again,_=read_stable(p,MAX_FILE);need(again==raw,"Complete evidence readback")
        self.files[name]=identity(raw);self.bytes+=len(raw)
        return self.files[name]

    def json(self,name,value):
        return self.put(name,canonical(value))

    def inventory(self):
        found={};total=0
        def fail(error):
            raise error
        for parent,dirs,names in os.walk(self.root,followlinks=False,onerror=fail):
            need(all(not (Path(parent)/d).is_symlink() for d in dirs),"No evidence directory symlink")
            for name in names:
                p=Path(parent)/name;n=p.relative_to(self.root).as_posix();relative(n)
                b,_=read_stable(p,MAX_FILE);found[n]=identity(b);total+=len(b)
                need(len(found)<=96 and total<=16*1048576,"Full actual prefix within fixed limit")
        return found

    def finish(self,passed,summary,error_records):
        self.json("RESULT.json",{"schema":"stateful-saved-audit-result-v1","passed":False,
            "pending_terminal":True,"numerical_checks_passed":passed,"summary":summary,
            "errors":error_records,"completed_status_authority":"TERMINAL plus real process exit and no failure override"})
        found=self.inventory()
        need(found==self.files,"Every written/unconfirmed/untracked audit file must match")
        self.json("OUTPUT_MANIFEST.json",{"schema":"stateful-saved-audit-output-manifest-v1",
                                         "files":found,"intentions":self.intentions.copy()})
        self.json("TERMINAL.json",{"schema":"stateful-saved-audit-terminal-v1","passed":passed,
           "manifest":self.files["OUTPUT_MANIFEST.json"],"result":self.files["RESULT.json"],
           "requires_real_exit_zero":True,"error_count":len(error_records),
           "model_or_gradient_replayed":False})
        fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def failed_finalization(self,error):
        # A partially or fully written apparent successful terminal is not erased.
        # This false override and the actual nonzero process exit defeat it.
        try:
            self.json("FINALIZATION_FAILURE.json",{"schema":"stateful-saved-audit-finalization-failure-v1",
                "passed":False,"error":error,"intentions":self.intentions,
                "actual_prefix":self.inventory()})
        except BaseException:
            traceback.print_exc()


def verify_completion(root,source_originals,source_stamps,manifest_sha,request_sha):
    """Complete evidence-byte gate; native process exit remains an external gate."""
    root=Path(root)
    need(root.is_absolute() and root==root.resolve() and root.is_dir()
         and not root.is_symlink(),"Existing canonical audit directory")
    files={};total=0
    def fail(error):
        raise error
    for parent,dirs,names in os.walk(root,followlinks=False,onerror=fail):
        need(all(not (Path(parent)/d).is_symlink() for d in dirs),"No output directory symlink")
        for name in names:
            p=Path(parent)/name;n=p.relative_to(root).as_posix();relative(n)
            raw,_=read_stable(p,MAX_FILE);files[n]=raw;total+=len(raw)
            need(len(files)<=96 and total<=16*1048576,"Complete actual evidence capacity")
    need("FINALIZATION_FAILURE.json" not in files,"No successful terminal over failure override")
    terminal=parse(files["TERMINAL.json"]);result=parse(files["RESULT.json"])
    manifest=parse(files["OUTPUT_MANIFEST.json"])
    same(terminal,{"schema":"stateful-saved-audit-terminal-v1","passed":True,
        "manifest":identity(files["OUTPUT_MANIFEST.json"]),"result":identity(files["RESULT.json"]),
        "requires_real_exit_zero":True,"error_count":0,"model_or_gradient_replayed":False},
        "Complete explicit successful saved-only terminal")
    same(result["schema"],"stateful-saved-audit-result-v1","New result schema")
    same(result["passed"],False,"RESULT remains a pending nonterminal record")
    same(result["pending_terminal"],True,"Final authority is terminal plus real exit")
    same(result["numerical_checks_passed"],True,"Completed mathematical readback")
    same(result["errors"],[],"No hidden audit error")
    same(result["summary"]["passed"],True,"Successful full summary")
    fields(manifest,("schema","files","intentions"),"Exact completed evidence manifest")
    same(manifest["schema"],"stateful-saved-audit-output-manifest-v1","New full output manifest")
    indexed={n:identity(b) for n,b in files.items() if n not in ("TERMINAL.json","OUTPUT_MANIFEST.json")}
    same(manifest["files"],indexed,"All full output bytes, no missing or extra prefix")
    intentions=manifest["intentions"]
    need(type(intentions) is list and len(intentions)==len(indexed),"Every attempted prefix write confirmed")
    same({row["name"]:{k:row[k] for k in ("bytes","sha256")} for row in intentions},indexed,
         "All write intentions match actual whole files")
    fixed=("REQUEST.original.json","SOURCE_BEFORE.json","INPUT_BEFORE.json",
       "EXECUTION_BINDING.json","NATIVE_COLLECTION_LINK.json","ORIGINAL_MEMBERS.json","INPUT_AUDIT.json",
       "PARAMETER_AUDIT.json","SOFT_ARRAYS_AUDIT.json","NORMALIZED_PROXY_AUDIT.private.json",
       "INTEGRATION_AUDIT.json","ACTUAL_BEFORE_AUDIT.private.json","ACTUAL_AFTER_AUDIT.private.json",
       "ACTUAL_DIFFERENCES.json","POLICY_COUNTS_DIAGNOSTIC.private.json","ORIGINAL_READ_ACCESS.json",
       "IDENTITIES_AFTER.json","RESULT.json","OUTPUT_MANIFEST.json","TERMINAL.json")
    expected=set(fixed)|{"sources/"+n for n in source_originals}
    expected|={"external/"+n+".original.json" for n in
               ("configuration","build","execution_source_manifest","native_collection")}
    same(set(files),expected,"Whole predefined successful audit namespace")
    need(sha(files["REQUEST.original.json"])==request_sha,"Externally fixed original audit request")
    request=parse(files["REQUEST.original.json"])
    same(request["reader_source_manifest_sha256"],manifest_sha,"Request binds this reader")
    need(sha(files["sources/SOURCE_MANIFEST.json"])==manifest_sha,"Original reader closure")
    for name,raw in source_originals.items():
        need(files["sources/"+name]==raw,"Complete reader source snapshot bytes")
    before=parse(files["SOURCE_BEFORE.json"]);post=parse(files["IDENTITIES_AFTER.json"])
    same(post["errors"],[],"Completed final identity observations")
    same(post["sources"],before,"Every reader source word and stamp stayed unchanged")
    initial=parse(files["INPUT_BEFORE.json"])
    need(set(initial)==set(post["external_inputs"])=={"archive","configuration","build",
         "execution_source_manifest","native_collection"},"Complete external input observations")
    for name,row in initial.items():
        same(row["descriptor"],request[name],"Original request descriptor")
        same(post["external_inputs"][name],{"identity":{k:request[name][k] for k in ("bytes","sha256")},
             "stat":row["stat"]},"Whole external input bytes/stamps before-after")
    for name,raw in source_originals.items():
        current,st=read_stable(Path(__file__).parent/name,262144)
        need(current==raw and tuple(st.values())==source_stamps[name],"Gate source unchanged")
    return {"schema":"stateful-saved-audit-complete-evidence-v1","passed":True,
       "files":len(files),"bytes":total,"terminal":identity(files["TERMINAL.json"]),
       "output_manifest":identity(files["OUTPUT_MANIFEST.json"]),"request_sha256":request_sha,
       "source_manifest_sha256":manifest_sha,"all_original_file_sha_and_namespace_checked":True,
       "numerical_reexecution":False,"model_reexecution":False,
       "actual_audit_process_exit_zero_must_be_bound_separately":True}

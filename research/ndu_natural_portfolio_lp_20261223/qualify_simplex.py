"""One predeclared synthetic qualification; original neural data are not inputs."""
import argparse
from dataclasses import fields, is_dataclass
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import types

ROOT = Path(__file__).resolve().parent
INHERITED = ROOT.parent / "ndu_natural_portfolio_solver_20261223"
NEW_FILES = {"exact_simplex.py","verify_standard.py","floor_elimination.py","simplex_cases.py",
             "qualify_simplex.py","SIMPLEX_DERIVATION_ZH.md","SIMPLEX_PROTOCOL.json"}
OLD_FILES = {"solver.py","solver_lp.py","solver_sources.py","solver_types.py","SOURCE_MANIFEST.json"}
OLD_MANIFEST_SHA = "6f921f0f1d170624c78c9ea7a31f205c6b83332aa85b06aafd08ac52b4ef020b"
FIELDS = ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
FORBIDDEN = {"torch","numpy","scipy","mpmath","transformers"}

def need(condition,message):
    if not condition:raise ValueError(message)

def encode(value):
    if type(value) is Fraction:return [str(value.numerator),str(value.denominator)]
    if is_dataclass(value):return {f.name:encode(getattr(value,f.name)) for f in fields(value)}
    if type(value) is dict:
        need(all(type(k) is str for k in value),"String record keys")
        return {k:encode(v) for k,v in value.items()}
    if type(value) in (list,tuple):return [encode(v) for v in value]
    need(value is None or type(value) in (str,bool,int),"No implicit floats or arbitrary objects")
    return value

def canonical(value):
    return (json.dumps(encode(value),sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode()

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def parse(raw):
    def pairs(rows):
        result={}
        for k,v in rows:
            need(k not in result,"Duplicate JSON field")
            result[k]=v
        return result
    def nonfinite(value):raise ValueError(value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=nonfinite)

def read(path,cap=262144):
    path=Path(path)
    need(path.is_absolute() and path.resolve()==path,"Canonical original source path")
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,
         "Bounded ordinary single-link source")
    stamp=lambda info:tuple(getattr(info,k) for k in FIELDS)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as inp:
        need(stamp(os.fstat(inp.fileno()))==stamp(before),"Opened original inode")
        raw=inp.read(cap+1)
        need(len(raw)==before.st_size and stamp(os.fstat(inp.fileno()))==stamp(before),
             "Complete unchanged source read")
    need(stamp(path.lstat())==stamp(before),"Original source path unchanged")
    return raw,dict(identity(raw),stat=dict(zip(FIELDS,stamp(before))))

def sources(expected_sha):
    manifest_raw,manifest_id=read(ROOT/"SIMPLEX_SOURCE_MANIFEST.json")
    need(identity(manifest_raw)["sha256"]==expected_sha,"Externally fixed whole source manifest")
    manifest=parse(manifest_raw)
    need(set(manifest)=={"schema","new_files","inherited_files"}
         and manifest["schema"]=="exact-positive-floor-LP-source-v1"
         and set(manifest["new_files"])==NEW_FILES
         and set(manifest["inherited_files"])==OLD_FILES,"Exact closed source namespaces")
    words={"new/SIMPLEX_SOURCE_MANIFEST.json":manifest_raw}
    observed={"new/SIMPLEX_SOURCE_MANIFEST.json":manifest_id}
    for prefix,root,entries in (("new",ROOT,manifest["new_files"]),
                                ("inherited",INHERITED,manifest["inherited_files"])):
        for name,expected in sorted(entries.items()):
            key=prefix+"/"+name
            words[key],observed[key]=read(root/name)
            need(identity(words[key])==expected,"Every prospective complete source identity")
    old=words["inherited/SOURCE_MANIFEST.json"]
    need(identity(old)["sha256"]==OLD_MANIFEST_SHA,"Unchanged original6f921 manifest")
    descriptors=parse(old)["files"]
    need(all(descriptors[n]==identity(words["inherited/"+n]) for n in OLD_FILES-{"SOURCE_MANIFEST.json"}),
         "Four unchanged legacy source modules; no new full-model audit")
    protocol=parse(words["new/SIMPLEX_PROTOCOL.json"])
    return words,observed,protocol

class Output:
    def __init__(self,path):
        self.root=Path(path).absolute()
        need(self.root.resolve()==self.root and not self.root.exists(),"Fresh non-symlink output")
        for source in (ROOT,INHERITED):
            need(not self.root.is_relative_to(source) and not source.is_relative_to(self.root),
                 "Output cannot overlap either source tree")
        self.root.mkdir(mode=0o700,parents=True,exist_ok=False)
        self.files={};self.total=0

    def write(self,name,raw,cap=4*1024**2):
        need(type(name) is str and name.isascii() and not name.startswith("/")
             and "\\" not in name and all(p not in ("",".","..") for p in name.split("/")),
             "Canonical output name")
        need(type(raw) is bytes and len(raw)<=cap and name not in self.files
             and self.total+len(raw)<=16*1024**2 and len(self.files)<256,"Bounded create-only full output")
        path=self.root/name;path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        need(path.parent.resolve()==path.parent,"No output parent symlink")
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"wb") as out:
            need(out.write(raw)==len(raw),"Complete write")
            out.flush();os.fsync(out.fileno())
        self.files[name]=identity(raw);self.total+=len(raw)
        return dict(name=name,**self.files[name])

    def json(self,name,value):return self.write(name,canonical(value))

    def check(self):
        seen={};total=0;directories=0
        def onerror(error):raise error
        for parent,dirs,names in os.walk(self.root,followlinks=False,onerror=onerror):
            parent=Path(parent);directories+=1
            need(directories<=256,"Bounded complete directory walk")
            need(stat.S_ISDIR(parent.lstat().st_mode),"Ordinary evidence directory")
            for child in dirs:need(stat.S_ISDIR((parent/child).lstat().st_mode),"No directory links")
            for name in names:
                path=parent/name;raw,_=read(path,16*1024**2)
                seen[path.relative_to(self.root).as_posix()]=identity(raw);total+=len(raw)
                need(len(seen)<=256 and total<=16*1024**2,"Complete output scan bounds")
        need(seen==self.files,"Exact complete output namespace and every retained byte")
        return self.json("OUTPUT_MANIFEST.json",{"files":seen,"bytes":self.total,
                         "schema":"exact-floor-LP-synthetic-complete-output-v1"})

def load_module(name,path,raw):
    need(name not in sys.modules,"Fresh module namespace")
    module=types.ModuleType(name);module.__file__=str(path);sys.modules[name]=module
    try:exec(compile(raw,str(path),"exec"),module.__dict__)
    except BaseException:
        sys.modules.pop(name,None);raise
    module._simplex_source_sha256=identity(raw)["sha256"]
    return module

def run(args):
    need(not sys.flags.optimize and sys.flags.isolated and sys.flags.dont_write_bytecode,
         "Fresh Python -I -B without optimization")
    os.umask(0o077);started=time.monotonic_ns()
    words,before,protocol=sources(args.source_manifest_sha256)
    need(type(args.preexecution_commit) is str and len(args.preexecution_commit)==40
         and all(c in "0123456789abcdef" for c in args.preexecution_commit),"Fixed publication identity")
    output=Output(args.output);completed=[];errors=[]
    def failure(stage,error):
        trace="".join(traceback.TracebackException.from_exception(error,capture_locals=False).format())
        sys.stderr.write(trace);row={"stage":stage,"type":type(error).__name__};errors.append(row)
        try:row["trace"]=output.write("FAILURE_%02d.original.txt"%len(errors),trace.encode())
        except BaseException:traceback.print_exc()
    try:
        for name,raw in sorted(words.items()):output.write("source_before/"+name,raw,262144)
        output.json("SOURCE_IDENTITIES_BEFORE.json",before)
        output.json("REQUEST.json",{"argv":sys.argv,"source_manifest_sha256":args.source_manifest_sha256,
                    "preexecution_commit":args.preexecution_commit,"automatic_retry":False,
                    "original_neural_data_inputs":False,"python_version":sys.version})
        modules={}
        for name in ("solver_types","solver_sources","solver","solver_lp"):
            modules[name]=load_module(name,INHERITED/(name+".py"),words["inherited/"+name+".py"])
        for name in ("exact_simplex","verify_standard","floor_elimination","simplex_cases"):
            modules[name]=load_module(name,ROOT/(name+".py"),words["new/"+name+".py"])
        cases=modules["simplex_cases"]
        need(list(cases.CASES)==protocol["case_order"] and len(cases.CASES)==27,"All27predeclared cases")
        for index,name in enumerate(cases.CASES):
            prefix="cases/%02d_%s/"%(index,name)
            capture=lambda tag,value,prefix=prefix:output.json(prefix+tag+".json",value)
            result=cases.run_case(name,modules["solver_lp"],modules["solver_types"],capture)
            output.json(prefix+"COMPLETE.json",{"name":name,"passed":True,"result":result})
            completed.append(name)
    except BaseException as error:failure("synthetic_qualification",error)
    finally:
        after={}
        for name in sorted(words):
            try:
                prefix,basename=name.split("/",1);root=ROOT if prefix=="new" else INHERITED
                raw,observed=read(root/basename)
                output.write("source_after/"+name,raw,262144);after[name]=observed
                need(raw==words[name] and observed==before[name],"Every declared source byte/stat unchanged")
            except BaseException as error:failure("source_postcheck:"+name,error)
        try:output.json("SOURCE_IDENTITIES_AFTER.json",after)
        except BaseException as error:failure("source_postcheck_retention",error)
    try:
        need(not any(k.split(".")[0] in FORBIDDEN for k in sys.modules),"No ML or numerical library imported")
        content={"schema":"exact-floor-LP-first-synthetic-content-v1","passed":False,
                 "finalization_pending":True,"completed_cases":completed,"failures":errors,
                 "all_cases_passed":not errors and len(completed)==27,
                 "source_manifest_sha256":args.source_manifest_sha256,
                 "preexecution_commit":args.preexecution_commit,"actual_neural_graphs_solved":0,
                 "no_model_codec_training_or_existing_experiment_reexecuted":True,
                 "elapsed_nanoseconds_before_finalization":time.monotonic_ns()-started}
        content_id=output.json("QUALIFICATION_CONTENT.json",content);manifest_id=output.check()
        terminal={"schema":"exact-floor-LP-first-synthetic-terminal-v1",
                  "passed":content["all_cases_passed"],"finalization_complete":True,
                  "content":content_id,"manifest":manifest_id,"actual_process_exit0_required":True,
                  "failure_override_must_be_absent":"FINALIZATION_FAILURE.json"}
        output.json("TERMINAL.json",terminal)
        return terminal
    except BaseException as error:
        failure("finalization",error)
        try:output.json("FINALIZATION_FAILURE.json",{"passed":False,"failures":errors})
        except BaseException:traceback.print_exc()
        return {"passed":False,"finalization_complete":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest-sha256",required=True)
    parser.add_argument("--preexecution-commit",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args();result=run(args);print(canonical(result).decode(),end="")
    return 0 if result.get("passed") is True and result.get("finalization_complete") is True else 1

if __name__=="__main__":raise SystemExit(main())

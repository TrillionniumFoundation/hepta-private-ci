"""Closed source/input and inherited standard-library identities, before science."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

SOURCE_NAMES={"uniform_algebra.py","uniform_fold.py","qualify_local.py","uniform_run.py",
              "gate.py","run_once.py","WORK_PLAN.json","SOURCE_BINDINGS.json","PROTOCOL_ZH.md"}
REFERENCE_NAMES={"interval_math.py","joint_interval_primitives.py",
                 "joint_global_bounds.py","joint_history_graph.py"}
INPUT_NAMES={"BATCH_RESULT.json","ACTUAL_EXIT.json","SCIENCE_RESULT_PUBLIC.json"}
RUNTIME_NAMES={"RUNTIME_BASE.json","RUNTIME_EXTRA.json"}
DOCUMENT_NAMES={"THEORY_ZH.md"}


def need(ok,label):
    if not ok: raise ValueError(label)


def identity(path):
    path=Path(path); resolved=path.resolve(strict=True); before=resolved.stat()
    need(stat.S_ISREG(before.st_mode),"ordinary_identity_target")
    digest=hashlib.sha256()
    with resolved.open("rb") as stream:
        for block in iter(lambda:stream.read(1048576),b""): digest.update(block)
    after=resolved.stat()
    fields=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
    need(all(getattr(before,k)==getattr(after,k) for k in fields),"stable_identity_read")
    return dict(path=str(path),resolved_path=str(resolved),bytes=after.st_size,
                sha256=digest.hexdigest())


def checked(row):
    for link in row.get("links",[]):
        need(os.readlink(link["path"])==link["target"],"runtime_symlink_target")
    got=identity(row["path"])
    need(got["resolved_path"]==row.get("resolved_path",row.get("resolved"))
        and all(got[k]==row[k] for k in ("bytes","sha256")),"fixed_file:"+row["path"])
    if "nlink" in row:
        need(Path(got["resolved_path"]).stat().st_nlink==row["nlink"],"runtime_link_count")
    return got


def closed(root,names):
    need(root.is_dir() and not root.is_symlink() and root.resolve()==root,"canonical_directory")
    members=list(root.iterdir())
    need({p.name for p in members}==set(names),"closed_directory:"+str(root))
    need(all(p.is_file() and not p.is_symlink() for p in members),"ordinary_closed_files")


def snapshot(args,loaded=False):
    here=Path(__file__).resolve().parent; base=here.parent
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
        and sys.flags.optimize==0 and __debug__,"isolated_no_site_no_bytecode_no_optimization")
    need(sys.pycache_prefix is not None,"explicit_cache")
    cache=Path(sys.pycache_prefix)
    need(cache.is_dir() and not cache.is_symlink() and cache.resolve()==cache
        and not any(cache.iterdir()),"fresh_empty_cache")
    need(not any(k.startswith("LD_") for k in os.environ),"no_loader_environment_overrides")
    closed(here,SOURCE_NAMES|{"SOURCE_FREEZE.json"})
    sf=identity(here/"SOURCE_FREEZE.json")
    need(sf["sha256"]==args.freeze_sha256,"actual_source_freeze")
    frozen=json.loads((here/"SOURCE_FREEZE.json").read_text())
    need(frozen["schema"]=="hepta.uniform-input.source-freeze.v1","source_freeze_schema")
    groups=(("sources",here,SOURCE_NAMES),("references",base/"references",REFERENCE_NAMES),
            ("inputs",base/"inputs",INPUT_NAMES),("runtime",base/"runtime",RUNTIME_NAMES),
            ("documents",base/"docs",DOCUMENT_NAMES))
    identities=[sf]; parsed={}
    for group,root,names in groups:
        closed(root,names|{"SOURCE_FREEZE.json"} if group=="sources" else names)
        need(set(frozen[group])==names,"freeze_group:"+group)
        for name,row in sorted(frozen[group].items()):
            got=identity(root/name)
            need(all(got[k]==row[k] for k in ("bytes","sha256")),"frozen:"+group+"/"+name)
            identities.append(got)
            if group in ("inputs","runtime") or name in ("WORK_PLAN.json","SOURCE_BINDINGS.json"):
                parsed[(group,name)]=json.loads((root/name).read_text())
    bindings=parsed[("sources","SOURCE_BINDINGS.json")]
    need(bindings["schema"]=="hepta.uniform-input.source-bindings.v1","binding_schema")
    for group in ("references","inputs","runtime"):
        need(set(bindings[group])==set(frozen[group]),"binding_group:"+group)
        need(all(all(bindings[group][name][key]==row[key] for key in ("bytes","sha256"))
                 for name,row in frozen[group].items()),"original_binding:"+group)
    rb=parsed[("runtime","RUNTIME_BASE.json")]; re=parsed[("runtime","RUNTIME_EXTRA.json")]
    need(rb["schema"]=="hepta.joint-step.numpy-runtime-base.v1"
        and re["schema"]=="hepta.selected-qplus-path.runtime-extra.v1","inherited_runtime_schema")
    need(sys.version==rb["python_version"] and sys.executable==rb["executable"],"actual_python")
    for row in rb["link_chain"]:
        need(os.readlink(row["path"])==row["target"],"interpreter_link_chain")
    for name in ("python_binary","libpython","venv_config"): identities.append(checked(rb[name]))
    stdroot=Path("/usr/lib/python3.14")
    expected={name:row for name,row in re["files"].items() if name.startswith(str(stdroot)+"/")}
    need(len(re["files"])==703 and len(expected)==692,"inherited_stdlib_scope_692_not_703")
    observed=set()
    for path in stdroot.rglob("*"):
        need(not (path.is_symlink() and path.is_dir()),"no_stdlib_directory_alias")
        if path.is_file() and path.suffix in (".py",".so"): observed.add(str(path))
    need(observed==set(expected),"exact_stdlib_inventory")
    need(not Path("/usr/lib/python314.zip").exists()
        and not Path("/usr/lib/python314.zip").is_symlink(),"no_unpinned_stdlib_archive")
    identities.extend(checked(row) for _,row in sorted(expected.items()))
    startup=re["startup_sys_path"]
    wanted=[str(here),str(base/"references"),*startup] if loaded else list(startup)
    need(sys.path==wanted,"closed_import_search_path")
    need("sitecustomize" not in sys.modules and "usercustomize" not in sys.modules,"no_site_hooks")
    need(not any(n.split(".")[0] in {"numpy","torch","scipy","finite_ndu","random"}
                 for n in sys.modules),"no_model_solver_or_RNG_import")
    actual=parsed[("inputs","ACTUAL_EXIT.json")]; old=parsed[("inputs","SCIENCE_RESULT_PUBLIC.json")]
    need(actual["schema"]=="hepta.shared-batch.actual-exit-public.v1"
        and actual["job_id"]==bindings["prior_job"] and actual["state"]=="succeeded"
        and actual["exit_code"]==actual["actual_child_exit"]==0
        and actual["timed_out"] is False and actual["cancelled"] is False
        and all(actual[k] is True for k in ("output_complete","output_durable",
             "terminal_publication_confirmed","stdout_eof","stderr_eof","source_before_after_equal"))
        and actual["stdout_bytes"]==87 and actual["stderr_bytes"]==0
        and actual["cleanup"]["complete"] is True and actual["cleanup"]["final_waitid"]=="ECHILD"
        and actual["cleanup"]["observed"]==[] and actual["errors"]==actual["io_errors"]==[],
        "actual_original_H_child_and_complete_streams")
    need(actual["science_commit"]==bindings["prior_science_commit"]
        and actual["execution_commit"]==bindings["prior_execution_commit"],"original_commit_binding")
    need(old["schema"]=="hepta.shared-input-joint-step.science-result.v1"
        and old["passed"] is True and old["source_input_runtime_before_after_equal"] is True
        and old["accepted_iterations"]==old["attempted_iterations"]==3
        and old["source_freeze_sha256"]==bindings["prior_source_freeze_sha256"]
        and old["artifact_count"]==45 and old["error"] is None and old["io_errors"]==[],
        "original_science_success")
    need(all(old["batch_result"][k]==frozen["inputs"]["BATCH_RESULT.json"][k]
             for k in ("bytes","sha256")),"old_result_points_to_exact_saved_batch")
    pub=identity(args.publication); identities.append(pub)
    need(pub["sha256"]==args.publication_sha256,"actual_publication_identity")
    receipt=json.loads(Path(args.publication).read_text())
    need(receipt["schema"]=="hepta.uniform-input.publication.v1"
        and receipt["source_freeze_sha256"]==sf["sha256"]
        and receipt["all_source_readbacks_equal"] is True
        and receipt["git_ref_exit_code"]==0 and receipt["git_ref_matches_commit"] is True
        and type(receipt["commit"]) is str and len(receipt["commit"])==40,
        "actual_new_source_publication")
    covered={row["resolved_path"] for row in identities}
    for name,module in tuple(sys.modules.items()):
        filename=getattr(module,"__file__",None)
        if isinstance(filename,str) and filename:
            need(str(Path(filename).resolve(strict=True)) in covered,"unfrozen_loaded_module:"+name)
    return dict(identities=identities,source_freeze_sha256=sf["sha256"],
                runtime_stdlib_files=692),frozen,parsed


def save(path,value):
    with Path(path).open("x",encoding="utf-8") as stream:
        json.dump(value,stream,allow_nan=False,sort_keys=True,separators=(",",":"))
        stream.write("\n");stream.flush();os.fsync(stream.fileno())


def inventory(root):
    rows=[]
    for path in sorted(Path(root).rglob("*")):
        need(not path.is_symlink(),"output_no_symlink")
        if path.is_dir(): continue
        row=identity(path)
        rows.append(dict(path=str(path.relative_to(root)),bytes=row["bytes"],sha256=row["sha256"]))
    return rows

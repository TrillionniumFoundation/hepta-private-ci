#!/usr/bin/env python3
"""Reconstruct one fixed HIA source and optionally build two fresh native images."""
import argparse, hashlib, importlib.util, json, os, stat, sys, traceback
from pathlib import Path
HERE=Path(__file__).resolve().parent

def need(value,message):
    if not value: raise ValueError(message)

def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def read(path):
    p=Path(path);a=p.lstat()
    need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and not p.is_symlink(),"ordinary complete input "+str(p))
    raw=p.read_bytes();b=p.lstat()
    need(len(raw)==a.st_size and all(getattr(a,k)==getattr(b,k) for k in
         ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")),
         "stable complete input "+str(p))
    return raw

def save(path,value):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("x") as f:f.write(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n")

def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def relative(name):
    p=Path(name)
    need(not p.is_absolute() and ".." not in p.parts and str(p)==name,"normalized package member")
    return p

def source_terminal(logs,t):
    for ch in ("stdout","stderr"):
        need(pin(read(logs/("runner."+ch)))==dict(bytes=t[ch+"_bytes"],sha256=t[ch+"_sha256"]),
             "complete original source stream "+ch)
    need(t["started"] and t["exit_code"]==0 and t["stdout_EOF"] and t["stderr_EOF"]
         and t["stderr_bytes"]==0 and not any(t.get(k) for k in
         ("timed_out","execution_error","forced_cleanup","cleanup_errors",
          "terminated_process_groups","running_descendants_after_cleanup")),
         "complete source terminal and original cleanup conditions")

def main():
    p=argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--source-only",action="store_true")
    p.add_argument("--compiler",type=Path);p.add_argument("--linker",type=Path)
    a=p.parse_args()
    need(__debug__ and sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,
         "isolated checked source and native build")
    need(a.source_only or a.compiler is not None and a.linker is not None,"fixed native tools required")
    lock_raw=read(HERE/"portable-lock.json");lock=json.loads(lock_raw)
    package_raw=read(HERE/"package.json");package=json.loads(package_raw)
    need(pin(package_raw)==lock["source_package"],"whole original one-body source package")
    frozen={}
    for name,want in list(lock["files"].items())+list(package["files"].items()):
        path=HERE/relative(name);need(pin(read(path))==want,"whole frozen input "+name);frozen[str(path)]=want
    frozen[str(HERE/"package.json")]=pin(package_raw)
    frozen[str(HERE/"portable-lock.json")]=pin(lock_raw)
    out=a.output.absolute();os.umask(0o022);out.mkdir(parents=True,exist_ok=False)
    result=dict(schema="heptatorch.int64-lowrank.portable-source-native.r150.v1",
                status="FAIL_PRESERVED",native_application_executed=False,Torch_executed=False,
                numerical_qualification_transferred=False,default_runtime_promoted=False,
                full_pytorch_rewrite_complete=False)
    try:
        source_input=out/"source-inputs";source_input.mkdir()
        for name in list(package["files"])+["package.json"]:
            raw=read(HERE/relative(name));target=source_input/relative(name)
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open("xb") as f:f.write(raw)
            need(read(target)==raw,"complete staged source input "+name)
        supervisor=HERE/"native/process.py";P=module(supervisor,"portable_int64_original_process")
        logs=out/"source-process";logs.mkdir()
        argv=[sys.executable,"-I","-S","-B",str(source_input/"compose.py")]
        save(logs/"request.json",dict(argv=argv,cwd=str(out),timeout_seconds=300))
        terminal=P.execute(argv,logs,300,cwd=out,mirror_stderr=True)
        save(logs/"terminal.json",terminal);source_terminal(logs,terminal)
        source_path=source_input/"out/aggregate.hepta";source=read(source_path)
        proof_path=source_input/"out/source-admission.json";proof_raw=read(proof_path);proof=json.loads(proof_raw)
        need(pin(source)==lock["source"]==proof["source"] and
             proof["status"]=="PASS_INT64_LOWRANK_SOURCE_INVERSE_AND_ORIGINAL_STATIC_GATES"
             and proof["functions"]==3397 and proof["unchanged_whole_function_bodies"]==3396,
             "actual full source producer and exact selected candidate")
        for key in ("whole_parent_inverse_exact","whole_edit_roundtrip_exact","all3397_original_SSA_checks",
                    "original_call_ABI_and_DAG_checked","original_dense_parser_checked",
                    "kernel_all170_admission_functions_unchanged",
                    "actual_kernel_both_admissions_dominate_first_allocation",
                    "kernel_prelude_has_only_original_error_word_writes","all_inputs_unchanged"):
            need(proof[key],"whole source admission "+key)
        need(proof["actual_highest_SSA_slot"]==1504,"unchanged original native slot bound")
        for filename,key in (("source-gates.json","source_gates"),("function-provenance.json","function_provenance")):
            need(pin(read(source_input/"out"/filename))==proof[key],"complete source proof "+filename)
        for name,want in package["files"].items():
            need(pin(read(source_input/relative(name)))==want,"all staged source inputs unchanged")
        inputs=dict(frozen);inputs[str(source_path)]=pin(source);inputs[str(proof_path)]=pin(proof_raw)
        result.update(source=pin(source),functions=3397,parent=proof["parent"],source_admission=pin(proof_raw),
                      source_terminal=terminal,whole_source_inverse_exact=True)
        if a.source_only:
            result["status"]="PASS_PORTABLE_SOURCE_ONLY"
        else:
            original_raw=read(HERE/"native/original-cold.py")
            start=b"  sup=Path(C['supervisor']);"
            end=b" except BaseException:result['error']=traceback.format_exc()"
            need(original_raw.count(start)==original_raw.count(end)==1,"whole original native block delimiters")
            extracted=original_raw[original_raw.index(start):original_raw.index(end)]
            extracted=b"\n".join(line[2:] if line.startswith(b"  ") else line for line in extracted.split(b"\n"))
            native_block=read(HERE/"native/original-native-block.py")
            need(extracted==native_block,"every original native block byte unchanged")
            original=module(HERE/"native/original-cold.py","portable_int64_original_inventory")
            owner_inverse=json.loads(read(HERE/"native/builder-owner-inverse.json"))
            need(owner_inverse["all_original_predicates_unchanged"] and owner_inverse["semantic_checks_removed"]==0,
                 "complete existing Owner builder inverse")
            owner_builder_rows={row["path"]:row for row in owner_inverse["files"]}
            need(len(owner_builder_rows)==3,"all original Owner builder transformations")
            R=out/"cold";R.mkdir()
            C=dict(builder=str(HERE/"native/builder"),builder_pins=lock["builder_pins"],
                   compiler=str(a.compiler.absolute()),linker=str(a.linker.absolute()),
                   tool_pins=lock["tool_pins"],supervisor=str(supervisor))
            save(R/"config.json",C)
            phases=[]
            native_result=dict(schema="heptatorch.original-native-block-current-source.r150.v1",
                               status="RUNNING",native_application_executed=False,Torch_executed=False)
            env=dict(__builtins__=__builtins__,Path=Path,sys=sys,json=json,importlib=importlib,
                     read=original.read,pin=original.pin,need=original.need,save=original.save,
                     inventory=original.inventory,C=C,R=R,inputs=inputs,
                     owner_builder_rows=owner_builder_rows,source=source,proof_raw=proof_raw,
                     phases=phases,result=native_result)
            exec(compile(native_block,str(HERE/"native/original-native-block.py"),"exec",
                         dont_inherit=True,optimize=0),env)
            need(native_result["status"]=="PASS_COMPLETE_PAIRED_COLD_BUILD" and
                 native_result["source"]==pin(source) and native_result["functions"]==3397 and
                 native_result["complete_products_identical"] and
                 native_result["complete_products_and_reports_reread_after_both_builds"] and
                 native_result["all_inputs_unchanged"],"all unchanged original native product/process predicates")
            native_result["status"]="PASS_COMPLETE_SOURCE_BOUND_PAIRED_NATIVE_PRODUCTS"
            native_result["processes"]=phases
            native_result["source_admission_scheme"]="complete one-function inverse plus original whole-source static gates"
            native_result["original_native_block_unmodified"]=True
            native_result["original_full_controller_source_prefix_executed"]=False
            native_result["earlier_ancestor_source_producers_reexecuted"]=False
            save(R/"report.json",native_result)
            result.update(status="PASS_PORTABLE_SOURCE_AND_PAIRED_NATIVE_BUILD",
                          native=native_result["native"],units=native_result["partition_units"],
                          products_per_build=native_result["product_count"],paired_report=pin(read(R/"report.json")),
                          original_native_block_unmodified=True,
                          original_native_product_mode_process_and_reread_predicates_preserved=True,
                          original_full_controller_source_prefix_executed=False)
        need(all(pin(read(path))==want for path,want in frozen.items()),"all complete frozen inputs unchanged")
        result["all_inputs_unchanged"]=True;result["frozen_inputs"]=frozen
    except BaseException:
        result["error"]=traceback.format_exc()
    save(out/"report.json",result)
    print(json.dumps({k:result[k] for k in ("status","source","native","functions","units","products_per_build","error") if k in result},sort_keys=True),flush=True)
    return int(result["status"] not in ("PASS_PORTABLE_SOURCE_ONLY","PASS_PORTABLE_SOURCE_AND_PAIRED_NATIVE_BUILD"))
if __name__=="__main__":raise SystemExit(main())

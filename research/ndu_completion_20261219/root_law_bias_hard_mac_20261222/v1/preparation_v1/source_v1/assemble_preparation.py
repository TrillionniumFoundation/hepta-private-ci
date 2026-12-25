"""Byte-only assembly. No source module is imported; runtime inventory must already be authorized."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import stat

SEEDS=(7103,8207,9301)


def need(ok,name):
    if not ok:
        raise ValueError(name)


def read(path,pin=None,limit=1<<24):
    path=Path(path)
    need(path.is_absolute() and path.resolve(strict=True)==path,"canonical_assembly_input")
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=limit,"bounded_assembly_input")
    raw=path.read_bytes()
    after=path.lstat()
    need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
         (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"stable_assembly_input")
    identity=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    need(pin is None or identity==pin,"exact_assembly_input")
    return raw,identity


def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    observed,pin=read(path)
    need(observed==raw,"complete_assembly_readback")
    return pin


def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def main():
    parser=argparse.ArgumentParser()
    for name in ("source","target","runtime","bindings","cost-config","output-parent"):
        parser.add_argument("--"+name,type=Path,required=True)
    for name in ("manifest-sha256","runtime-sha256","bindings-sha256","cost-config-sha256"):
        parser.add_argument("--"+name,required=True)
    a=parser.parse_args()
    raw,pin=read(a.source/"MANIFEST.json")
    need(pin["sha256"]==a.manifest_sha256,"fixed_review_source_manifest")
    manifest=json.loads(raw)
    supplied={}
    for name in ("runtime","bindings","cost_config"):
        raw,pin=read(getattr(a,name))
        need(pin["sha256"]==getattr(a,name+"_sha256"),"fixed_supplied_"+name)
        supplied[name]=(raw,json.loads(raw))
    runtime=supplied["runtime"][1]
    need(runtime["schema"]=="hepta.hard-mac.stdlib-runtime.v1"
         and runtime["interpreter"] in runtime["files"],"explicit_stdlib_runtime_inventory")
    for path,pin in runtime["files"].items():
        read(Path(path),pin,1<<27)
    config=supplied["cost_config"][1];pins=supplied["bindings"][1]
    need(config["schema"]=="hepta.hard-mac.cost-input-paths.v1"
         and set(config["models"])==set(map(str,SEEDS))
         and pins["schema"]=="hepta.root-law-bias.hard-mac.source-input-bindings.v1",
         "fixed_training_paths")
    a.target.mkdir(parents=False,exist_ok=False)
    need(a.output_parent.is_absolute() and a.output_parent.resolve(strict=True)==a.output_parent
         and not a.output_parent.is_relative_to(a.target),"external_owned_outputs")
    inventory={}
    for name,pin in manifest["files"].items():
        relative=Path(name)
        need(not relative.is_absolute() and str(relative)==name
             and all(part not in ("",".","..") for part in relative.parts),"safe_source_name")
        raw,_=read(a.source/name,{key:pin[key] for key in ("bytes","sha256")})
        if name.endswith(".py"):
            ast.parse(raw.decode("utf-8"),filename=name)
        inventory[name]=write(a.target/name,raw)
    inventory["RUNTIME_BINDINGS.json"]=write(a.target/"RUNTIME_BINDINGS.json",supplied["runtime"][0])
    inventory["INPUT_BINDINGS.json"]=write(a.target/"INPUT_BINDINGS.json",supplied["bindings"][0])
    configs={"costs":config,"directions":dict(schema="hepta.hard-mac.direction-input-paths.v1",
        cost_result_root=str(a.output_parent/"costs-v1"/"worker"))}
    tree=ast.parse((a.target/"source/qualify_preparation.py").read_text())
    cases=next(ast.literal_eval(node.value) for node in tree.body
               if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="CASES" for t in node.targets))
    configs["qualification"]=dict(schema="hepta.hard-mac.synthetic-qualification.v1",
                                  cases=list(cases),original_input_reads=0)
    fixed={config["data_path"]:{k:pins["data"][k] for k in ("bytes","sha256")}}
    fixed.update({str(Path(config["baseline_root"])/name):pin for name,pin in pins["baseline_files"].items()})
    for seed in SEEDS:
        label=str(seed)
        fixed[str(Path(config["old_frozen_root"])/"fixed_directions"/("CERTIFICATE_"+label+".json"))]=pins["fixed_gradient_certificates"][label]
        for role in ("actor","generator","checkpoint"):
            fixed[config["models"][label][role]]={k:pins["original_models"][label][role][k] for k in ("bytes","sha256")}
    phases={}
    for phase,(child,owner,final,outer,memory) in {
        "qualification":(60,75,110,120,1<<29),
        "costs":(600,650,890,900,1<<29),
        "directions":(850,900,1190,1200,1<<31)}.items():
        name="PHASE_"+phase+".json"
        inventory[name]=write(a.target/name,encoded(configs[phase]))
        output=a.output_parent/(phase+"-v1")
        need(not output.exists() and not output.is_symlink(),"fresh_fixed_phase_output")
        phases[phase]=dict(config=name,child_seconds=child,owner_seconds=owner,
            final_seconds=final,outer_seconds=outer,memory_bytes=memory,cpu_percent=100,
            output_bytes=1<<28,start_free_bytes=1<<29,keep_free_bytes=1<<28,
            output_root=str(output),owner_cache=str(output/"owner_cache"),
            child_cache=str(output/"child_cache"),fixed_inputs=fixed if phase=="costs" else {})
    frozen=dict(schema="hepta.hard-mac.preparation-freeze.v1",root=str(a.target),
        files=inventory,phases=phases,source_review_manifest_sha256=a.manifest_sha256,
        new_cost_vectors=0,new_LPs=0,new_models=0,new_qualifications=0)
    freeze_pin=write(a.target/"SOURCE_FREEZE.json",encoded(frozen))
    need({str(p.relative_to(a.target)) for p in a.target.rglob("*") if p.is_file()}==
         set(inventory)|{"SOURCE_FREEZE.json"},"complete_assembled_inventory")
    for name,pin in inventory.items():
        read(a.target/name,pin)
    print(json.dumps(dict(root=str(a.target),source_freeze=freeze_pin,
        files=len(inventory)+1,byte_and_AST_only=True,source_imports=0),sort_keys=True))


if __name__=="__main__":
    main()

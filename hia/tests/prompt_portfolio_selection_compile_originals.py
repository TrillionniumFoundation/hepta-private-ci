"""Independent original Rust build; all code and dependency bytes must be frozen."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

def identity(path):
    path=Path(path)
    raw=path.read_bytes()
    return dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def verify(row):
    assert identity(row["path"])==row, row["path"]

def compile_originals(spec, output):
    output=Path(output)
    output.mkdir(exist_ok=False)
    for row in spec["oracle_inputs"]+spec["dependency_inputs"]+[spec["rustc"]]:
        verify(row)
    rustc=spec["rustc"]["path"]
    env=dict(os.environ)
    removed=[key for key in env if key.startswith(("HEPTA_","CODEX_HIA_")) or key in ("HIA_SOURCE","LD_PRELOAD")]
    for key in removed: env.pop(key,None)
    # Existing CODEX_SANDBOX values are retained. No PATH/toolchain substitution.
    commands=[]; binaries={}
    root=Path(spec["oracle_root"]).resolve(strict=True)
    dependencies=Path(spec["dependency_directory"]).resolve(strict=True)
    sha2=Path(spec["sha2_rlib"]).resolve(strict=True)
    assert sha2.parent==dependencies
    assert str(sha2) in {row["path"] for row in spec["dependency_inputs"]}
    def run(args,name):
        result=subprocess.run(args,env=env,capture_output=True,timeout=300)
        (output/(name+".stdout")).write_bytes(result.stdout)
        (output/(name+".stderr")).write_bytes(result.stderr)
        commands.append(dict(argv=args,returncode=result.returncode,timeout_seconds=300))
        (output/"commands.json").write_text(json.dumps(commands,indent=2)+"\n")
        assert result.returncode==0, (name,result.returncode)
    for name,opt,overflow in (("checked","0","yes"),("optimized","2","no")):
        typed=output/("libtypes-"+name+".rlib")
        executable=output/("oracle-"+name)
        common=[rustc,"--edition=2024","-C","opt-level="+opt,"-C","overflow-checks="+overflow,
                "-L","dependency="+str(dependencies)]
        run(common+["--crate-name","codex_hepta_types","--crate-type","rlib",
                    str(root/"types/lib.rs"),"--extern","sha2="+str(sha2),"-o",str(typed)],name+"-types")
        run(common+["--crate-name","prompt_selection_original",str(root/"oracle_main.rs"),
                    "--extern","codex_hepta_types="+str(typed),"-o",str(executable)],name+"-driver")
        binaries[name]=identity(executable)
    for row in spec["oracle_inputs"]+spec["dependency_inputs"]+[spec["rustc"]]:
        verify(row)
    report=dict(schema="hepta.prompt-selection-original-build.v1",passed=True,
                binaries=binaries,commands=commands,removed_selector_keys=sorted(removed),
                original_source_revision="feea324da4e46b22af16614e10872a248b11800a",
                semantic_reference="Seven exact original function/type blocks plus four complete original type modules")
    (output/"report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    return binaries

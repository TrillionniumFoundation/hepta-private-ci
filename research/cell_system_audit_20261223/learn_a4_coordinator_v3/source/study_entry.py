"""Explicit source-reviewed single-controller entry; no dataset work on import."""
import argparse
import pathlib
import sys

def main():
    require_runtime = (sys.flags.optimize==0 and sys.dont_write_bytecode and sys.flags.isolated==1)
    if not require_runtime:
        raise RuntimeError("use the original isolated, unoptimized, no-bytecode controller")
    parser=argparse.ArgumentParser()
    parser.add_argument("--inputs",required=True)
    parser.add_argument("--inputs-sha256",required=True)
    parser.add_argument("--go",required=True)
    parser.add_argument("--go-sha256",required=True)
    args=parser.parse_args()
    source=pathlib.Path(__file__).resolve().parent
    root=source.parent
    sys.path.insert(0,str(source))
    from bindings import require,pin,pinned,checked_path
    from science_gate import admit_study
    cp,gp=pin(args.inputs,1048576),pin(args.go,65536)
    require(cp["sha256"]==args.inputs_sha256 and gp["sha256"]==args.go_sha256,
            "original explicit input and GO bytes")
    config=admit_study(cp,gp,root)
    require(pathlib.Path(config["source_root"])==root,"same complete frozen source tree")
    output=checked_path(config["output_directory"])
    require(not output.exists() and output.parent.is_dir(),"new original study output only")
    transport=checked_path(config["transport_root"])
    require(not transport.exists() and transport.parent.is_dir(),"new short original transport root")
    for key in ("python","a2_binary"):
        pinned(config[key],128*1024*1024)
    import runtime_owner
    binding=runtime_owner.configure(config["runtime_owner_contract"])
    require(binding["contract"]==config["runtime_owner_contract"]
            and binding["controller"]["executable"]==config["python"]["path"],
            "original explicitly bound controller Python")
    from reference_loader import load_references
    modules=load_references(root/"references")
    transport.mkdir(mode=0o700)
    from study_driver import run
    return run(root=output,source_root=root,config_pin=cp,go_pin=gp,config=config,modules=modules)

if __name__=="__main__":
    raise SystemExit(main())

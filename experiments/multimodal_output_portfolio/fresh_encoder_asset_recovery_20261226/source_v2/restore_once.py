"""Explicit single-role entry. No network or install occurs without root authority."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from recovery_common import Guard,error_record,parse,stable,sha

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--role",choices=("model","resolve","environment"),required=True)
    p.add_argument("--source",required=True);p.add_argument("--source-manifest",required=True)
    p.add_argument("--authorization",required=True);args=p.parse_args()
    g=Guard(args);passed=False;error=None
    try:
        g.setup()
        if args.role=="model":
            from restore_model import run
        elif args.role=="resolve":
            from resolve_wheels import run
        else:
            from restore_environment import run
        answer=run(g)
        g.put("RETURNED_ROLE_RESULT.json",answer)
        total=sum(p.lstat().st_size for p in g.root.rglob("*") if p.is_file() and not p.is_symlink())
        g.put("OUTPUT_CAP_CHECK.json",{"actual_regular_file_bytes":total,"cap":g.limits["output_cap_bytes"]})
        if total>g.limits["output_cap_bytes"]:raise ValueError("completed role output exceeds fixed capacity")
        # Revalidate every original source byte before publishing role success.
        mf=stable(g.source/"SOURCE_MANIFEST.json",1048576)
        if sha(mf)!=args.source_manifest:raise ValueError("source changed during role")
        for row in parse(mf)["members"]:
            b=stable(g.source/row["path"],1048576)
            if len(b)!=row["bytes"] or sha(b)!=row["sha256"]:raise ValueError("source changed during role")
        g.gate()
        g.put("RESULT.json",{"schema":"hepta.encoder-recovery.result.v1","status":"PASSED",
            "role":args.role,"source_manifest_sha256":args.source_manifest,
            "actual_source_commit":g.auth["actual_source_commit"],"result":answer,
            "science_calls":0,"model_imports":0})
        passed=True
    except BaseException as exc:
        error=error_record(exc)
        if g.root is not None:
            try:g.put("FAILURE.json",{"role":args.role,"error":error,"science_calls":0,"model_imports":0})
            except BaseException as secondary:g.errors.append({"phase":"failure_record","error":error_record(secondary)})
    return 0 if g.finish(passed,error) else 1
if __name__=="__main__":raise SystemExit(main())

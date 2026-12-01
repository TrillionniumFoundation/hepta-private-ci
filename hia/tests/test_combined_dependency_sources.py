"""Exact combined dependency custody: independently exercise the physical current pair."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from file_update_oracle import dependencies as admission
from file_update_oracle import combined_source_history as combined
from file_update_oracle import external_migration_source_history as external
from file_update_oracle import oauth2_source_history as epoch
from file_update_oracle import otel_source_history as otel
from file_update_oracle import windows_fleet_source_history as fleet

ROOTS=(epoch.VENDOR,otel.CRATE,external.CRATE,*fleet.CRATES)
CASES=(
    (epoch.VENDOR,"examples/github.rs","physical OAuth2 source changed","complete OAuth2 vendor inventory changed","captured OAuth2 vendor identity changed"),
    (otel.CRATE,"src/config.rs","physical OTEL source changed","complete OTEL source inventory changed","captured OTEL crate identity changed"),
    (external.CRATE,"src/config_values.rs","physical external migration source changed","complete external migration source inventory changed","combined captured crate identity changed"),
    (fleet.CRATES[0],"src/allocation.rs","physical Windows fleet source changed","complete Windows fleet source inventory changed","combined captured crate identity changed"),
    (fleet.CRATES[1],"src/env.rs","physical Windows fleet source changed","complete Windows fleet source inventory changed","combined captured crate identity changed"),
)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo",required=True,type=Path)
    parser.add_argument("--original-root",required=True,type=Path)
    parser.add_argument("--report",required=True,type=Path)
    args=parser.parse_args()
    repo=args.repo.resolve(strict=True)
    original={p:subprocess.check_output(["git","-C",str(args.original_root),"show","a2014bc6bfa1c1c9957edb3f14f8ae7d9ddcc095:"+p]) for p in admission.ROOT_FILES}
    report={"schema":"codex.hia.combined-dependency-source-controls.v1","passed":False,"tests":0,"controls":[],"failures":[],"errors":[]}
    try:
        actual={p:(repo/p).read_bytes() for p in admission.ROOT_FILES}
        from file_update_oracle import dalek5_source_history as dalek
        successor=dalek.matches_pair(actual)
        from file_update_oracle import chrono_four_edge_source_history as chrono_four
        four_successor=chrono_four.matches_pair(actual)
        four_paths=tuple(chrono_four.history()[0]["source_hunks"]) if four_successor else ()
        if admission._pair_identity(actual)!=combined.COMBINED and not successor:raise RuntimeError("combined control requires exact physical pair")
        proof=admission.admit_workspace_sources(repo,original)
        assert proof["restored"]==original
        expected_inverses=([4,2,1,1,4,24] if successor else [2,1,1,4,24])
        if four_successor:expected_inverses=[4,*expected_inverses]
        assert [x["complete_package_inverses"] for x in proof["report"]["inverse"]]==expected_inverses
        nested=proof["report"]["oauth2_source_history"]["otel_source_history"]["combined_source_history"]
        assert ("dalek5_source_history" in nested)==successor
        assert ("chrono_four_edge_source_history" in nested.get("dalek5_source_history",{}))==four_successor
        assert len(nested["external_crate"]["files"])==68
        assert {p:len(v["files"]) for p,v in nested["fleet_crates"].items()}=={fleet.CRATES[0]:21,fleet.CRATES[1]:14}
        assert not proof["report"]["dependency_graph_equivalence_claimed"]
        assert not nested["windows_execution_qualified"]
        admission.verify_workspace_sources(proof)
        report["physical_source_admission"]=proof["report"]
        report["controls"].append({"name":"complete-physical-combined-pair","passed":True})
        def control(name,relative,operation,expected,terminal=False):
            with tempfile.TemporaryDirectory(prefix="hia-combined-custody-") as tmp:
                fixture=Path(tmp)
                for base in ROOTS:shutil.copytree(repo/base,fixture/base,symlinks=True)
                for path in (*admission.ROOT_FILES,"MODULE.bazel.lock",*four_paths):
                    target=fixture/path
                    target.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copy2(repo/path,target)
                initial=admission.admit_workspace_sources(fixture,original)
                assert initial["restored"]==original
                admission.verify_workspace_sources(initial)
                path=fixture/relative
                if operation=="mutate":path.write_bytes(path.read_bytes()+b"\n")
                elif operation=="missing":path.unlink()
                elif operation=="extra":path.write_bytes(b"unreviewed\n")
                elif operation=="inode":
                    replacement=fixture/"replacement"
                    shutil.copy2(path,replacement)
                    os.replace(replacement,path)
                else:raise RuntimeError("unknown control operation")
                try:
                    if terminal:admission.verify_workspace_sources(initial)
                    else:admission.admit_workspace_sources(fixture,original)
                except RuntimeError as exc:
                    if expected not in str(exc):raise
                    report["controls"].append({"name":name,"passed":True,"rejection":str(exc)})
                else:raise AssertionError("invalid input was accepted: "+name)
        for i,(base,leaf,changed,inventory,inode) in enumerate(CASES):
            control(f"source-content-{i}",f"{base}/{leaf}","mutate",changed)
            control(f"missing-source-{i}",f"{base}/{leaf}","missing",inventory)
            control(f"extra-source-{i}",f"{base}/unreviewed-combined-control.rs","extra",inventory)
            control(f"terminal-identical-inode-{i}",f"{base}/{leaf}","inode",inode,True)
        for p in admission.ROOT_FILES:
            control("input-byte-drift-"+p,p,"mutate","unreviewed or mixed workspace dependency source pair")
            control("terminal-inode-"+p,p,"inode","captured dependency source identity changed",True)
        control("bazel-lock-byte-drift","MODULE.bazel.lock","mutate","unreviewed or mixed Chrono four-edge source set" if four_successor else ("unreviewed or mixed Dalek source triple" if successor else "combined Bazel lock differs"))
        control("bazel-terminal-inode","MODULE.bazel.lock","inode","captured OAuth2 source identity changed",True)
        admission.verify_workspace_sources(proof)
        report["tests"]=len(report["controls"])
        assert report["tests"]==27
        report["passed"]=True
    except Exception as exc:
        report["errors"].append(repr(exc))
        report["tests"]=len(report["controls"])
        raise
    finally:
        with args.report.open("x") as handle:
            json.dump(report,handle,indent=2)
            handle.write("\n")

if __name__=="__main__":main()

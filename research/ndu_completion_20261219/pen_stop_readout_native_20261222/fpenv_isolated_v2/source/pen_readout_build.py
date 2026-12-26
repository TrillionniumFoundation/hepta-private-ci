"""One retained PNPS test binary, inventory and eight exact cases; original PEN Owner."""
from pathlib import Path
import json
import os
import byte_inputs as bio
import build_profile
import pen_prepare
import pen_checks
import worker_checks as checks

BINARY="hepta-pen-pair-experiment"
ARTIFACT_NAMES=("wire_tests",)
ARTIFACT_COPY_CAP=16*1024**2


# Only the one Cargo-selected executable uses this unchanged local link contract.
CARGO_LINK_CHECK_CAP=4
CARGO_DEPS_ENTRY_CAP=4096
CARGO_LINK_STAT_CAP=CARGO_LINK_CHECK_CAP*(CARGO_DEPS_ENTRY_CAP+12)

def read_cargo_artifact(path,target,key,phase,deadline,limit,book,*,keep=False,expected=None):
    """Read one regular Cargo inode through one name or an observed exact same-target pair."""
    bio.require(key in ARTIFACT_NAMES and phase in ("retain","after") and
        len(book["checks"])<CARGO_LINK_CHECK_CAP and
        not any(r["name"]==key and r["phase"]==phase for r in book["checks"]),
        "four_unique_Cargo_link_checks")
    row=dict(name=key,phase=phase,path=str(path),names=[str(path)],metadata=None,
        directories_before={},directories_after={},fixed_main_probe=None,
        scan_entries=0,scan_complete=False,pin=None,complete=False,first_error=None)
    book["checks"].append(row)
    def error(exc):
        if row["first_error"] is None:
            row["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])
    def stated(p):
        bio.check_time(deadline)
        bio.require(book["lstat_calls"]<CARGO_LINK_STAT_CAP,"bounded_Cargo_link_lstats")
        book["lstat_calls"]+=1
        return list(bio.stamp(p.lstat()))

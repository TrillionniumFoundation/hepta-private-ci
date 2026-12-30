"""Seal completed paths and failures before importing the independent numeric oracle."""
from pathlib import Path
from .tq_contract import MAX_FILES,MAX_RETAINED_ARTIFACT_BYTES
from .tq_io import read,write,identity

def inventory(root):
    root=Path(root);rows={}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():raise ValueError("qualification never delivers links")
        if path.is_file():
            name=str(path.relative_to(root));raw=read(path,maximum=4*1024*1024,empty=True)
            rows[name]=identity(raw)
    if len(rows)>MAX_FILES or sum(r["bytes"] for r in rows.values())>MAX_RETAINED_ARTIFACT_BYTES:
        raise ValueError("complete artifact bound includes all partial and private files")
    return rows

def seal(output,cases,faults):
    output=Path(output);rows=inventory(output)
    value=dict(schema="hepta.copy-three-selection-seal.v1",complete=True,
        cases=cases,faults=faults,files=rows,oracle_not_yet_imported=True,
        actual_owner_model_execution_finished=True,preserved_private_bytes_included=True,authority="DENY_ALL")
    pin=write(output/"SELECTION_SEAL.json",value)
    return value,pin

def verify(output,seal):
    for name,pin in seal["files"].items():
        read(Path(output)/name,pin,maximum=4*1024*1024,empty=True)
    return dict(files=len(seal["files"]),bytes=sum(r["bytes"] for r in seal["files"].values()),all_exact=True)

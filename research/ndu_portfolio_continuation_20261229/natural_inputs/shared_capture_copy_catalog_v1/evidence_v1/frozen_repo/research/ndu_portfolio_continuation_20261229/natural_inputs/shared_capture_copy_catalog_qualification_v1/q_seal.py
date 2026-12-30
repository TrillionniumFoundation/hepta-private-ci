"""A one-way, complete trajectory/native evidence seal before numerical or target scoring."""
from pathlib import Path
from .q_io import read,write,decoded,identity

def seal_choices(output,cases,recovery,source_freeze):
    output=Path(output);files={}
    for p in sorted(output.rglob("*")):
        relative=p.relative_to(output)
        if not p.is_file() or "fresh_inputs" in relative.parts:continue
        if p.suffix.lower() not in (".json",".tsv",".log",".f32"):continue
        files[str(relative)]=identity(read(p,maximum=8*1024*1024,empty=True))
    recovery_case=None
    if recovery is not None:
        recovery_case=dict(directory="recovery",policy="ndu",complete=True,
            comparison_only=False,result=files["recovery/RESULT.json"])
    seal=dict(schema="hepta.copy-catalog-selection-seal.v1",complete=True,cases=cases,
        recovery_case=recovery_case,files=files,source_freeze=source_freeze,
        policy_reselection_after_seal=False,current_future_values_read_before_seal=False,
        independent_roots_evaluated_before_seal=0,original_catalog_unchanged=True,
        original_private_owner_databases_not_relabelled_as_public=True)
    pin=write(output/"SELECTION_SEAL.json",seal);return seal,pin

def verify_seal_files(output,seal):
    for name,pin in seal["files"].items():
        read(Path(output)/name,pin,maximum=8*1024*1024,empty=True)
    return dict(seal["files"])

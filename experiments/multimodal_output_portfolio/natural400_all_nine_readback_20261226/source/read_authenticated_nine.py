"""Callable read-only integration; source-only until independently published/admitted.

The caller supplies a durable retainer, an exact root-authored binding path,
its size and SHA256. This module starts no process and writes no old artifact.
The normal/executor wrapper is a separate required release gate.
"""
from pathlib import Path
from nine_input_admission import Reader,admit,ROOT
from nine_authenticated_selection import integrate

def read_authenticated_nine(binding_path,binding_record,*,retain):
    expected=Path(ROOT).parent/"ALL_NINE_INPUT_BINDING.root.json"
    if Path(binding_path)!=expected or str(Path(binding_path))!=str(binding_path):
        raise ValueError("Only the fixed independent root-authored input binding")
    if binding_record!={"bytes":3466,"sha256":"efbe3fd9f913864a16e33cdbcec7c718f402342e9e45e58ed3f21d10b591ab30"}:
        raise ValueError("Root-provided exact original input binding pin")
    reader=Reader(retain)
    binding=reader.take(binding_path,binding_record,"root_input_binding",cap=262144)
    values,admission=admit(binding,reader)
    result=integrate(binding,values,admission,reader,retain)
    retain("complete_readonly_integration_return_before_assert",result)
    return result

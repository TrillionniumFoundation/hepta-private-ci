"""Distinct desktop environment boundary; no provider identity is fabricated."""
import importlib
import os
from pathlib import Path
import sys
from ep_bootstrap import checked_file, parse
from ep_boundary import need


def preparation_record(root, check):
    check()
    root=Path(root)
    context=os.environ.get('NDU_DESKTOP_PROJECTION_CONTEXT')
    need(type(context) is str and len(context.encode())<=65536,
         'Actual desktop context is required; no Colab attestation fallback')
    mf=parse(checked_file(root/'SOURCE_MANIFEST.json',cap=2 << 20))
    controls=root/'controls'
    names=('desktop_io','desktop_contract','desktop_normal','desktop_admission','desktop_environment')
    for name in names:
        p=controls/(name+'.py')
        checked_file(p,mf['files']['controls/'+name+'.py'])
        old=sys.modules.get(name)
        need(old is None or Path(old.__file__).resolve()==p,'Same frozen desktop control namespace')
    if str(controls) not in sys.path:sys.path.insert(0,str(controls))
    helper=importlib.import_module('desktop_environment')
    return helper.current_record(root,context.encode(),check)

"""Derive the four-page catalog directly from the previously validated index and run its offline checks."""
from pathlib import Path
import sys,subprocess,runpy,hashlib
p=Path(__file__).resolve().parent
s=runpy.run_path(str(p/'page417.py'))
catalog,root=s['prepare']((p.parent/'work414/responses/index.bin').read_bytes(),'bddb70ffdff44a9ffc5355f1b41b71552a98a7f7e1520072c1b4dc8fdd32b785')
if hashlib.sha256(catalog).hexdigest()!='07a597901ef0f1db156c90229c8ba3251af700912669b8c6e122deba60d3e439':raise ValueError('catalog')
f=p/'catalog.bin'
if not f.exists():
    with f.open('xb') as fp:fp.write(catalog)
if f.read_bytes()!=catalog:raise ValueError('different catalog')
for entry,ref in [('test417.py','results417.json'),('choose417.py','choices417.json')]:
    result=subprocess.run([sys.executable,'-ISBO',entry],cwd=p,capture_output=True,check=True)
    if result.stdout!=(p/ref).read_bytes():raise ValueError(entry)
print('PASS four pages and policy costs')

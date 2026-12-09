from pathlib import Path
import ast,base64,hashlib,io,json,zipfile
d=Path(__file__).resolve().parent
up=d.parents[1]/'scripts'/'hepta_cells'
files={n:(d/n).read_bytes() for n in ('study.py','verify.py','PLAN.json')}
for name in ['semantic.py','__init__.py']:files['hepta_cells/'+name]=(up/name).read_bytes()
files['CREDIT.txt']=b'Robert Duin (1998). Multiple Features. UCI Machine Learning Repository. https://doi.org/10.24432/C5HC70 . CC BY 4.0. Original six aligned data files; only UCI archive retrieval and numerical processing.\n'
hashes={n:[len(b),hashlib.sha256(b).hexdigest()] for n,b in files.items()}
assert hashes['hepta_cells/semantic.py'][1]=='134dcbd903cea0d1bbeae28e13209d7d65a047dd6614f7c6136fd9adf617ca5c'
for n,b in files.items():
 if n.endswith('.py'):ast.parse(b)
archive=io.BytesIO()
with zipfile.ZipFile(archive,'w') as z:
 for name,b in sorted(files.items()):
  info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
s=(d/'runner.tmpl').read_text().replace('__FROZEN_DATA__',repr(base64.b64encode(archive.getvalue()).decode())).replace('__FROZEN_MANIFEST__',repr(hashes))
ast.parse(s);(d/'source.py').write_text(s);hashes['source.py']=[len(s.encode()),hashlib.sha256(s.encode()).hexdigest()]
(d/'FROZEN.json').write_text(json.dumps(dict(files=hashes,scientific_fits_before_freeze=0),indent=2)+'\n')
print(hashes['source.py'])

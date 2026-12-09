"""Freeze tested native program bytes, protocol and public input identity."""
import ast,base64,hashlib,io,json,sys,zipfile
from pathlib import Path
d=Path(__file__).resolve().parent
repo=Path(sys.argv[1]);prov=json.loads(Path(sys.argv[2]).read_bytes())
spec={k:prov[k] for k in ("url","size","zip_sha256","members")}
assert len(spec["members"])==6 and spec["size"]>50_000_000
files={n:(d/n).read_bytes() for n in ["study.py","held.py","reduce.py","PLAN.zh-CN.md"]}
for n in ["__init__","semantic","retention","plastic_bank","subspace_retention","improvement_program"]:
    name="hepta_cells/"+n+".py";files[name]=(repo/"scripts"/name).read_bytes()
files["CREDIT.txt"]=b"Anguita, Ghio, Oneto, Parra, Reyes-Ortiz (2013). Human Activity Recognition Using Smartphones, UCI Machine Learning Repository. https://doi.org/10.24432/C54S4K. CC BY 4.0. Study uses the published numeric feature, activity and subject files.\n"
f={n:[len(b),hashlib.sha256(b).hexdigest()] for n,b in files.items()}
assert f["hepta_cells/subspace_retention.py"][1]=="3fa0722eada1bf4c870f8214eed66fdb9d193194113b3acddca8df0642d54f84"
assert f["hepta_cells/improvement_program.py"][1]=="bc308e7667ad20147ac76cdfa64da3565927ebf37706cfab5cb69313c2476284"
ar=io.BytesIO()
with zipfile.ZipFile(ar,"w") as z:
    for n,b in sorted(files.items()):
        if n.endswith(".py"):ast.parse(b)
        info=zipfile.ZipInfo(n,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
source=(d/"runner.tmpl").read_text().replace("__FROZEN_CONTENT__",repr(base64.b64encode(ar.getvalue()).decode())).replace("__FROZEN_HASH__",repr(f)).replace("__UCI_SPEC__",repr(spec))
ast.parse(source);(d/"source.py").write_text(source);(d/"FROZEN.json").write_text(json.dumps(dict(source=[len(source.encode()),hashlib.sha256(source.encode()).hexdigest()],files=f,dataset=spec,har_scientific_fits_before_freeze=0),indent=2)+"\n")
print(len(source.encode()),hashlib.sha256(source.encode()).hexdigest())

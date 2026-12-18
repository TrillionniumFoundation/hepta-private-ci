import json,hashlib,pathlib,zipfile
from urllib.parse import urlsplit,unquote
root=pathlib.Path('/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1')
raw=(root/'dependencies_resolution_v2/frozen_wheels.json').read_bytes()
assert len(raw)==19606 and hashlib.sha256(raw).hexdigest()=='013c095d57360945af49b453cfe910f97fe887def85d15f6a0c4056dda23f0c8'
rows=json.loads(raw)['wheels']
assert len(rows)==14
out=[]
for row in rows:
 name=unquote(urlsplit(row['url']).path.rsplit('/',1)[1]); p=root/'dependencies_install_v2/wheelhouse'/name
 assert p.is_file() and not p.is_symlink() and p.stat().st_size<=512*1024**2
 with zipfile.ZipFile(p) as z:
  entries=[{'name':v.filename,'size':v.file_size,'flag_bits':v.flag_bits} for v in z.infolist() if v.filename.endswith('.dist-info/METADATA')]
 out.append({'wheel':name,'bytes':p.stat().st_size,'metadata_entries':entries})
print(json.dumps({'source_plan_sha256':hashlib.sha256(raw).hexdigest(),'read_only':True,'packages_imported':False,'wheel_count':len(rows),'wheels':out},sort_keys=True))

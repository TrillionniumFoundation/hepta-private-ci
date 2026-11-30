"""Bundle the approved self-contained Colab profile, without any caption or held input."""
import base64
import hashlib
import json
from pathlib import Path
import zlib
import numpy as np

root=Path(__file__).resolve().parent.parent
with np.load(root/'working/train_dev.npz') as inputs:
    hashes={key:hashlib.sha256(inputs[key].tobytes()).hexdigest() for key in ('images','captions','owners')}
mods={f:(root/f).read_text() for f in ('inputs.py','model.py','binding.py','fit.py','quotes.json')}
mods['cloud_study.py']=(root/'cloud/study.py').read_text();mods['array_hashes.json']=json.dumps(hashes)
packed=base64.b85encode(zlib.compress(json.dumps(mods).encode(),9)).decode()
runner="""import base64,json,zlib,sys,os,tempfile
from pathlib import Path
output=Path.cwd()/'result.json'
folder=Path(tempfile.mkdtemp());os.chdir(folder);sys.path.insert(0,str(folder))
for name,text in json.loads(zlib.decompress(base64.b85decode(DATA))).items():
    Path(name).write_text(text)
from cloud_study import cuda_study
result=cuda_study()
output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\\n')
"""
artifact='DATA='+repr(packed)+'\n'+runner
compile(artifact,'cloud_coco.py','exec')
(root/'cloud/cloud_coco.py').write_text(artifact);print(len(artifact),hashlib.sha256(artifact.encode()).hexdigest())

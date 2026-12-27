"""Closed-source GPU scientific bootstrap; independent after-image original."""
import os,sys,json,hashlib,runpy
from pathlib import Path
EXPECTED = {'gpu_admission.py': {'bytes': 6603, 'sha256': '386c735bd64ecd2921df95a714516b2060e5e832d698ce1a29952025efeb1021'}, 'gpu_arguments.py': {'bytes': 1175, 'sha256': '052ee03f3ff057d382320e3d848296de67f6a3e17ca0825bc0379cae86a96d73'}, 'gpu_encode_calls.py': {'bytes': 7378, 'sha256': 'badf9fbc50677ca18d3dd6af0eff18e7ccd140dbcb64d038c3e5921319720b29'}, 'gpu_io.py': {'bytes': 5371, 'sha256': '1179c1b5c33e004dcb501859abc1ea434931c611d23f90c6cfda491858830cd9'}, 'gpu_returns.py': {'bytes': 10141, 'sha256': '4f2f9e0d15a1307b2392169eaacf45024568ab0e3f2c577ba0b0b56fededb6ab'}, 'gpu_tensor_words.py': {'bytes': 4477, 'sha256': '33fd5c4df34210b359ec9f60e9c26461e42eae5a68e70f4f56cff73386b6e1cc'}, 'neural_media_codecs.py': {'bytes': 7793, 'sha256': '434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f'}, 'run_gpu_encoder.py': {'bytes': 8274, 'sha256': '9511005e3d4ae6d558ec41d955f428ee0762c656d598f2aec1a6fd08d3502e4d'}}
def need(v,c):
 if not v:raise ValueError(c)
private=Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])
bundle=json.loads((private/'SCIENCE_SOURCES.json').read_bytes())
need(set(bundle)==set(EXPECTED),'Exact reviewed source closure')
root=Path.cwd()/'science_source';root.mkdir(mode=0o700,exist_ok=False)
for name,expected in EXPECTED.items():
 raw=bundle[name]['text'].encode('utf8')
 need(len(raw)==expected['bytes'] and hashlib.sha256(raw).hexdigest()==expected['sha256'],'Whole source bytes')
 fd=os.open(root/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 need((root/name).read_bytes()==raw,'Whole installed source readback')
sys.path.insert(0,str(root))
try:runpy.run_path(str(root/'run_gpu_encoder.py'),run_name='__main__')
finally:
 after={}
 for name,expected in EXPECTED.items():
  raw=(root/name).read_bytes();after[name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
 report={'schema':'ndu.gpu-encoder.source-after.v1','passed':after==EXPECTED,'files':after}
 with open(Path.cwd()/'GPU_SOURCE_AFTER.json','x') as f:
  json.dump(report,f,sort_keys=True,separators=(',',':'));f.flush();os.fsync(f.fileno())
 need(after==EXPECTED,'All source after-images')

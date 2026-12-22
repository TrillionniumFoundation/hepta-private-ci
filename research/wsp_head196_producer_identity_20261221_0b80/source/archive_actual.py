"""Preserve original diagnostic outputs; byte I/O only, no numerical modules."""
from pathlib import Path
import hashlib,json,os,zipfile
ROOT=Path('/tmp/wsp0b80-ownc-head196-producer-diagnostic-v1')
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def main():
 manifest_raw=(ROOT/'actual/OUTPUT_MANIFEST.json').read_bytes()
 assert pin(manifest_raw)==dict(bytes=3236,sha256='95a4106a1b638f9ae403f599d53f4ea4941482907b425bd17714c91c4cd5ca46')
 records=json.loads(manifest_raw);files={}
 for item in records:
  name=item['name'];assert not Path(name).is_absolute() and '..' not in Path(name).parts
  b=(ROOT/'actual'/name).read_bytes();assert pin(b)=={k:item[k] for k in ('bytes','sha256')};files['actual/'+name]=b
 for name in ('OUTPUT_MANIFEST.json','TERMINAL_RESOURCE_CHECK.json'):
  files['actual/'+name]=(ROOT/'actual'/name).read_bytes()
 assert pin(files['actual/TERMINAL_RESOURCE_CHECK.json'])==dict(bytes=110,sha256='a71011a6c6ed1c0eb21ad773770b3dba18a8c132d5dc9221aec52cecf98765dd')
 assert set(files)=={'actual/'+str(p.relative_to(ROOT/'actual')) for p in (ROOT/'actual').rglob('*') if p.is_file()}
 files['archive_actual.py']=Path(__file__).read_bytes()
 index=dict(schema='hepta.firstcase-diagnostic.raw-archive.v1',files={n:pin(b) for n,b in files.items()},numerical_calls=0)
 files['ARCHIVE_MANIFEST.json']=(json.dumps(index,sort_keys=True,separators=(',',':'))+'\n').encode()
 name='Hepta_First368_Producer_Diagnostic_Raw_Outputs_20261221_0b80.private.zip'
 with zipfile.ZipFile(ROOT/name,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for n,b in sorted(files.items()):
   info=zipfile.ZipInfo(n,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100600<<16;z.writestr(info,b)
 record=dict(filename=name,**pin((ROOT/name).read_bytes()),members=len(files),original_outputs=len(records)+2,original_output_bytes=sum(len(b) for n,b in files.items() if n.startswith('actual/')),numerical_calls=0)
 raw=(json.dumps(record,sort_keys=True,separators=(',',':'))+'\n').encode()
 with (ROOT/'ACTUAL_ARCHIVE_RECEIPT.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 print(raw.decode(),end='',flush=True)
if __name__=='__main__':main()

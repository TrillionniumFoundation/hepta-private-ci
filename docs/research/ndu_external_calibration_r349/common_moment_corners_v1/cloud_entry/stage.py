import base64, hashlib, json, os, sys
from pathlib import Path

def pin(data):
 return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
raw=sys.stdin.buffer.read(1048577)
if len(raw)>1048576:
 raise ValueError('bounded stage stdin')
p=json.loads(raw)
if p['schema']!='hepta.r349.corner-cloud-stage.v1':
 raise ValueError('fixed stage schema')
root=Path(p['root'])
if not root.is_absolute() or '..' in root.parts:
 raise ValueError('absolute owned root')
root.mkdir(exist_ok=False)
rows=[]
for f in p['files']:
 name=f['name']
 if Path(name).name!=name or name in ('.','..'):
  raise ValueError('flat stage filename')
 data=base64.b64decode(f['content'],validate=True) if f['encoding']=='base64' else f['content'].encode()
 if pin(data)!={k:f[k] for k in ('bytes','sha256')}:
  raise ValueError('source stage pin')
 fd=os.open(root/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o400)
 primary=None
 try:
  offset=0
  while offset<len(data):
   n=os.write(fd,data[offset:])
   if n<=0: raise OSError('short stage write')
   offset+=n
  os.fsync(fd)
 except BaseException as exc:
  primary=exc
  raise
 finally:
  try: os.close(fd)
  except BaseException:
   if primary is None: raise
 actual=(root/name).read_bytes()
 if actual!=data: raise ValueError('whole stage readback')
 rows.append({'name':name,**pin(actual),'mode':oct((root/name).stat().st_mode&0o777)})
print(json.dumps({'schema':p['schema'],'complete':True,'root':str(root),'files':rows,'scientific_entries':0},sort_keys=True),flush=True)

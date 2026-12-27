import base64,hashlib,json,os,resource,sys
from pathlib import Path
raw=sys.stdin.buffer.read((1<<20)+1)
if len(raw)>1<<20 or hashlib.sha256(raw).hexdigest()!='3c67994436239ff8acc177c16319d74de10db7cebafdf0a692a30d48bc1cc1e4':raise ValueError('Exact static transport')
x=json.loads(raw);root=Path('/home/qian-qi/work/ndu-text-block-development-n2-29c21622-20261226-v3')
os.umask(0o077);root.mkdir(exist_ok=False)
resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20));resource.setrlimit(resource.RLIMIT_CPU,(60,60))
for name,data in [('PREPARE_SOURCE.py',x['script'].encode()),('SOURCE_PACKET.zlib',base64.b64decode(x['packet_base64'],validate=True))]:
 with (root/name).open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 if (root/name).read_bytes()!=data:raise OSError('Full static write')
os.execv('/usr/bin/python3.14',['/usr/bin/python3.14','-I','-S','-B',str(root/'PREPARE_SOURCE.py'),str(root/'SOURCE_PACKET.zlib'),x['compressed_sha256']])

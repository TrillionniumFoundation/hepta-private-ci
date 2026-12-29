import base64,zlib
d=base/'step155/fixed154/conformance196/r1'
rec=(d/'attempts.jsonl').read_bytes()
rows=[json.loads(x) for x in rec.splitlines()]
logs={}
for i,r in enumerate(rows):
 assert r['index']==i
 b=(d/(str(i)+'.log')).read_bytes()
 assert pin(b)==r['sha256'] and len(b)==r['bytes']
 raw=b.decode()
 t=raw.replace(str(Path.home()),'<HOME>')
 if not r['passed']:print('failure',i,r['code'],t[:780],flush=True)
 if t!=raw:print('redact',i,flush=True)
 assert '/home/'not in t and '/Users/'not in t
 logs[str(i)]=t
print('rows',len(rows),pin(rec),flush=True)
if len(rows)==28:
 out=base64.b64encode(zlib.compress(json.dumps(dict(records=rec.decode(),logs=logs),sort_keys=True).encode(),9))
 f=d/'selected.zb64'
 if not f.exists():
  with f.open('xb')as fd:fd.write(out)
 assert f.read_bytes()==out
 print('selected',len(out),pin(out),flush=True)
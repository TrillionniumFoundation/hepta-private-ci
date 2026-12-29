import base64,zlib,re
w=base/'step155/fixed154'
s=w/'positive195'
r=(s/'results.json').read_bytes()
o=json.loads(r)
assert pin((w/'verified.json').read_bytes())==o['inventory']
assert json.loads((w/'verified.json').read_bytes())['tree']==o['tree']
assert [json.loads(x)for x in (s/'attempts.jsonl').read_bytes().splitlines()]==o['records']
capture={}
for rec in o['records']:
 tag=rec['tag'];assert re.fullmatch('[a-zA-Z0-9_-]+',tag)
 raw=(s/(tag+'.log')).read_bytes()
 assert len(raw)==rec['size'] and pin(raw)==rec['sha256']
 text=raw.decode()
 if '/home/' in text or '/Users/'in text:
  text=text.replace(str(Path.home()),'<HOME>')
  print('normalized',tag,flush=True)
 assert '/home/'not in text and '/Users/'not in text
 capture[tag]=text
out=json.dumps(dict(results=r.decode(),logs=capture),sort_keys=True).encode()
b=base64.b64encode(zlib.compress(out,9))
with (s/'replay.zb64').open('xb') as f:f.write(b)
print('summary',len(out),len(b),pin(b),pin(r),o['status'],flush=True)

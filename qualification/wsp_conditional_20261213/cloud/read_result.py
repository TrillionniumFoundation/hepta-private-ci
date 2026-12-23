from pathlib import Path
import hashlib,base64,json,gzip,sys
sha=lambda b:hashlib.sha256(b).hexdigest()
s=Path(sys.argv[1]).read_text().splitlines()
r=json.loads(next(v[8:]for v in s if v.startswith('RECEIPT ')))
b=base64.b64decode(next(v[7:]for v in s if v.startswith('RESULT ')),validate=True)
assert r['source_sha256']==sha(Path(sys.argv[2]).read_bytes())==r['intent_hash']
assert r['state']=='COLLECTED' and r['output_sha256']==sha(b)
a=json.loads(gzip.decompress(b))
print(list(a),a.get('stage'),a.get('complete'),str(a.get('failure'))[:200])
out=Path(sys.argv[3]);out.write_text(json.dumps(a,ensure_ascii=False))
keep={k:r[k]for k in ['state','provider','created_at','updated_at','source_sha256','output_sha256']}
out.with_suffix('.receipt.json').write_text(json.dumps(keep,indent=2)+'\n')

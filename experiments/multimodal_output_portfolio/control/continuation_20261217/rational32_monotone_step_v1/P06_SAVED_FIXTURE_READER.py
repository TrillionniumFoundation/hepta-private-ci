import json,lzma,zipfile,io,hashlib
from fractions import Fraction as F
from collections import defaultdict
b=open('.audit_tmp/originals_59_failed_prefix.zip.xz','rb').read()
assert hashlib.sha256(b).hexdigest()=='27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130'
z=lzma.decompress(b)
assert hashlib.sha256(z).hexdigest()=='ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67'
with zipfile.ZipFile(io.BytesIO(z)) as a:
 raw=a.read('train_baseline/tree_00.json');t=json.loads(raw)
D=51137740800;kn=49133810081;h=defaultdict(int)
for leaf in t['leaves']:
 q=F(*map(int,t['payloads'][leaf['payload_ids'][1]]['quality']));n=q*D-kn;assert n.denominator==1
 h[int(n)]+=leaf['count']
rows=sorted(h.items());assert sum(c for n,c in rows)==1024 and sum(n*c for n,c in rows)==0
floor=sum(c*((n*2**32)//D) for n,c in rows)
assert F(floor,1024*2**32)==F(-43,2**40)
print(json.dumps({'member_sha256':hashlib.sha256(raw).hexdigest(),'D':str(D),'kappa_numerator':str(kn),'groups':[{'signed_numerator':str(n),'count':c}for n,c in rows],'floor_Q32_weighted_sum_raw_count':str(floor),'Q16_signed_floor_numerator':str(floor*64)},separators=(',',':')))

import hashlib,json,pathlib,struct
source=pathlib.Path('/home/qian-qi/work/hepta-pendigits-official-1596-v1/pendigits.tes')
data=source.read_bytes()
assert len(data)==234366
assert hashlib.sha256(data).hexdigest()=='8bd03229c5c5291fefe43e45465dd948d2645bf23328b9d993e0b777666b2015'
rows=[]
for line in data.decode('ascii').splitlines():
 fields=[x.strip() for x in line.split(',')]
 assert len(fields)==17 and all(x and all('0'<=c<='9' for c in x) for x in fields)
 values=list(map(int,fields))
 assert all(0<=x<=100 for x in values[:16]) and 0<=values[16]<=9
 rows.append(bytes(values[:16]))
assert len(rows)==3498
packet=b'PEN8RAW1'+struct.pack('<I',len(rows))+b''.join(rows)
digest=hashlib.sha256(packet).hexdigest()
expected='6d1a47dcee9ee65376e3b46b621250de4ea71ae548405531311ab67ee82eca81'
record={'schema':'hepta.pendigits.official-to-pen8raw1-check.v1','scope':'This run deterministically reconstructs a packet from the official CSV; it is not recovery or fabrication of a historical file. No model or predictions executed.','input':{'path':str(source),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()},'format':'ASCII CSV has exactly 17 unsigned decimal columns; columns 1..16 are coordinate u8 0..100, column 17 is original true digit label 0..9. Original row order is retained.','true_label_rule':'Only range/field validation of original column 17; labels are omitted from PEN8RAW1. No label counts, model selection or scientific quality measurement.','rows':len(rows),'packet':{'format':'PEN8RAW1 (8 ASCII bytes) + little-endian u32 row count + row-major 16 coordinate u8 per row','bytes':len(packet),'sha256':digest,'historical_expected_sha256':expected,'matches_historical_digest':digest==expected},'historical_reader':{'commit':'22e2aa9fac5d6c4aa230210d52a49c5645db86cc','git_blob':'c7f20c58748e950ba6cd55e512672c3285c519ff'},'model_execution':False}
assert digest==expected
out=pathlib.Path('/var/tmp/hepta-rsi-1596-recovery/pendigits-route-3e0477-v2')
p=out/'OFFICIAL_TEST_PACKET_CHECK.json'
encoded=(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode()
with p.open('xb') as f:f.write(encoded)
print(encoded.decode(),end='')
print(json.dumps({'receipt_bytes':len(encoded),'receipt_sha256':hashlib.sha256(encoded).hexdigest(),'receipt_git_blob':hashlib.sha1(b'blob '+str(len(encoded)).encode()+b'\0'+encoded).hexdigest()}))

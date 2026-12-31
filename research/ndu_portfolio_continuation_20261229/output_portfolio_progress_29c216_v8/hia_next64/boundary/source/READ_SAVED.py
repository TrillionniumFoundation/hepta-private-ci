import hashlib,json,math,struct,sys
from pathlib import Path
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
base=Path(sys.argv[1]);fixture=json.loads((base/"FIXTURES.original.json").read_bytes())
lines=(base/"native.stdout").read_text("ascii").splitlines()
assert len(lines)==len(fixture["cases"])==32
out=[]
for i,(line,c) in enumerate(zip(lines,fixture["cases"])):
 parts=line.split();assert len(parts)==4 and int(parts[0])==i
 bits,direction,got=(int(x,16) for x in parts[1:])
 assert parts[1]==c["bits"] and parts[2]==c["direction"]
 expected=int(c["result"],16)
 if direction not in (0,1) or (bits&0x7fffffffffffffff)>0x7ff0000000000000:reference=0x7ff8000000000000
 else:
  x=struct.unpack(">d",bits.to_bytes(8,"big"))[0]
  target=math.inf if direction else -math.inf
  reference=int.from_bytes(struct.pack(">d",math.nextafter(x,target)),"big")
 assert got==expected==reference,(i,c["id"],parts[3],c["result"],hex(reference))
 out.append(dict(id=c["id"],bits=parts[1],direction=parts[2],result=parts[3],expected=c["result"],reference=f"{reference:016x}",passed=True))
result=dict(schema="hepta-hia-next64-independent-saved-v1",passed=True,count=len(out),native_calls_here=0,fixture_input=pin((base/"FIXTURES.original.json").read_bytes()),native_stdout=pin((base/"native.stdout").read_bytes()),reference="CPython math.nextafter plus declared canonicalization",cases=out)
print(json.dumps(result,sort_keys=True))

from pathlib import Path
import hashlib,struct,json
u=lambda n:struct.pack(">Q",n)
s=lambda n:struct.pack(">q",n)
ident=lambda t:u(len(t.encode()))+t.encode()
q=1<<24
cell="cell:materializer";encoder=hashlib.sha256(b"materializer-test-identity-encoder").digest()
def head(g,w,b):
 return (b"hepta.neuron.cell-head.v1"+ident(cell)+u(g)+encoder+u(2)+u(1)+s(q)
  +u(len(w))+b"".join(map(s,w))+u(len(b))+b"".join(map(s,b)))
base=head(7,[q,0,0,q,0,0],[0,0,q//2])
candidate=head(8,[q,q//2,0,q,0,0],[0,-q//4,q//2])
stream=b"hepta.intelligence.cell-head-candidate.v1"+u(len(base))+base+hashlib.sha256(base).digest()+u(8)+u(2)
for address,pid,raw in [(b"\0"+u(1)+b"\0"+u(0),"parameter:one",1<<31),(b"\1"+b"\1","parameter:two",-(1<<30))]:
 stream+=address+ident("layer:declared")+ident(pid)+s(raw)+s(-(1<<32))+s(1<<32)+hashlib.sha256(b"caller-supplied-evidence").digest()
out=Path("/tmp/hepta_rsi_1596/materializer_e3a_staging/review")
for name,blob in [("CANDIDATE_BASE.bin",base),("CANDIDATE_OUTPUT.bin",candidate),("CANDIDATE_REQUEST.bin",stream)]:
 (out/name).write_bytes(blob)
record={name:{"size":len(blob),"sha256":hashlib.sha256(blob).hexdigest()} for name,blob in [("base",base),("candidate",candidate),("request",stream)]}
(out/"INDEPENDENT_CANONICAL_FIXTURE.json").write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps(record))

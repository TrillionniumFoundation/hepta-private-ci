"""Rebuild the depth-three version of the fixed synthetic archive. No private source inputs."""
from pathlib import Path
import json,runpy,sys
P=Path(__file__).resolve().parent
m=runpy.run_path(str(P/"reuse404.py"))
s=m["store"]
c=runpy.run_path(str(P/"collect404.py"))
run,outer=c["verify"](P/"sample404.json")
frames=m["reproduce"](c,run["control"],outer)
hrq=c["files"]["owner396.hrq"]
wire=s["encode"](hrq,frames,3,True)
reference=json.loads((P/"results404.json").read_bytes())
expected=next(t for t in reference["layouts"] if t["format"]=="dictionary" and t["depth_limit"]==3)
m["need"](expected["sha256"]==m["sha"](wire) and len(wire)==expected["archive_bytes"],"dictionary archive")
for i,frame in enumerate(frames):
    m["need"](s["read"](wire,i)[:2]==(hrq,frame),"record")
if len(sys.argv)==2:
    with Path(sys.argv[1]).open("xb") as f:f.write(wire)
else:
    m["need"](len(sys.argv)==1 and wire==(P/"archive404.hrs").read_bytes(),"identical archive")
print(m["sha"](wire),len(wire))

"""Public thin entry: limits and scientific work belong to a separate OS driver."""
import base64,hashlib,json,os,subprocess,sys,zlib
from pathlib import Path
root=Path.cwd()
compressed=base64.b85decode("__PACKET_B85__")
decoder=zlib.decompressobj();packet=decoder.decompress(compressed,2*1024*1024+1)
if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or len(packet)>2*1024*1024:
 raise ValueError("bounded exact public packet")
if hashlib.sha256(packet).hexdigest()!="__PACKET_SHA__":
 raise ValueError("entry packet identity")
sources=json.loads(packet)["sources"];modules={}
for name,expected in (("TRANSPORT_DRIVER.py","__DRIVER_SHA__"),("transport_io.py","__HELPER_SHA__"),("volume_stream.py","__STREAM_SHA__")):
 row=sources["transport/"+name]
 if type(row["identity"]["bytes"]) is not int or not 0 <= row["identity"]["bytes"] <= 65536 or row["identity"]["sha256"]!=expected:
  raise ValueError("bounded transport module identity")
 decoder=zlib.decompressobj();raw=decoder.decompress(base64.b85decode(row["compressed_b85"]),row["identity"]["bytes"]+1)
 if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or len(raw)!=row["identity"]["bytes"] or hashlib.sha256(raw).hexdigest()!=expected:
  raise ValueError("exact transport module")
 modules[name]=raw
stage=root/"structured_context_entry";stage.mkdir(mode=0o700,exist_ok=False)
for name,raw in list(modules.items())+[("PACKET.json",packet)]:
 with (stage/name).open("xb") as stream:
  stream.write(raw);stream.flush();os.fsync(stream.fileno())
env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1");env.pop("PYTHONPATH",None)
code=subprocess.call([sys.executable,"-B",str(stage/"TRANSPORT_DRIVER.py"),str(stage/"PACKET.json")],cwd=root,env=env)
if code:raise SystemExit(code)

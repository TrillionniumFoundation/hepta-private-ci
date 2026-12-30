"""Public thin entry: limits and scientific work belong to a separate OS driver."""
import base64,hashlib,os,subprocess,sys,zlib
from pathlib import Path
root=Path.cwd()
driver=base64.b64decode("__DRIVER_B64__",validate=True)
helper=base64.b64decode("__HELPER_B64__",validate=True)
compressed=base64.b85decode("__PACKET_B85__")
decoder=zlib.decompressobj();packet=decoder.decompress(compressed,2*1024*1024+1)
if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or len(packet)>2*1024*1024:
 raise ValueError("bounded exact public packet")
if hashlib.sha256(driver).hexdigest()!="__DRIVER_SHA__" or hashlib.sha256(helper).hexdigest()!="__HELPER_SHA__" or hashlib.sha256(packet).hexdigest()!="__PACKET_SHA__":
 raise ValueError("entry transport identity")
stage=root/"shared_capture_joint_entry";stage.mkdir(mode=0o700,exist_ok=False)
for name,raw in [("TRANSPORT_DRIVER.py",driver),("transport_io.py",helper),("PACKET.json",packet)]:
 with (stage/name).open("xb") as stream:
  stream.write(raw);stream.flush();os.fsync(stream.fileno())
env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1");env.pop("PYTHONPATH",None)
code=subprocess.call([sys.executable,"-B",str(stage/"TRANSPORT_DRIVER.py"),str(stage/"PACKET.json")],cwd=root,env=env)
if code:raise SystemExit(code)

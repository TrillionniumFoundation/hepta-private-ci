import base64,hashlib,os,subprocess,sys,zlib
from pathlib import Path
root=Path.cwd()
driver=base64.b64decode("__DRIVER_B64__",validate=True)
packet=zlib.decompress(base64.b85decode("__PACKET_B85__"))
if hashlib.sha256(driver).hexdigest()!="__DRIVER_SHA__" or hashlib.sha256(packet).hexdigest()!="__PACKET_SHA__":
 raise ValueError("entry transport identity")
stage=root/"implicit_ndu_entry";stage.mkdir(mode=0o700,exist_ok=False)
for name,raw in [("TRANSPORT_DRIVER.py",driver),("PACKET.json",packet)]:
 with (stage/name).open("xb") as stream:stream.write(raw)
env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1")
code=subprocess.call([sys.executable,"-B",str(stage/"TRANSPORT_DRIVER.py"),str(stage/"PACKET.json")],cwd=root,env=env)
if code:raise SystemExit(code)

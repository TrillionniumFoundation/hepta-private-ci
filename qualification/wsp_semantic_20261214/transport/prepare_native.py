"""Stage a separate research executable from published native sources; no replay."""
import sys,json,hashlib,shutil,subprocess,base64,time,os
from pathlib import Path
cfg=json.load(sys.stdin);root=Path(cfg['output']);root.mkdir(parents=True,exist_ok=False)
source=Path(cfg['native_source']);pins=cfg['pins'];sha=lambda b:hashlib.sha256(b).hexdigest()
for name,dig in pins.items():assert sha((source/name).read_bytes())==dig, name
crate=root/'crate';shutil.copytree(source,crate,ignore=shutil.ignore_patterns('target','.git'))
extra=crate/'src/bin/transport-economics.rs';extra.parent.mkdir(exist_ok=True);extra.write_text(cfg['code'])
cargo='/home/alex/.cargo/bin/cargo'
commands=[([cargo,'+1.95.0','fmt','--manifest-path',str(crate/'Cargo.toml'),'--all'], 'format'),
 ([cargo,'+1.95.0','build','--offline','--locked','--release','--manifest-path',str(crate/'Cargo.toml'),'--bin','transport-economics','--target-dir',str(root/'target')],'build')]
records=[]
for cmd,name in commands:
 t=time.monotonic();p=subprocess.run(cmd,text=True,capture_output=True,timeout=360)
 (root/(name+'.log')).write_text(p.stdout+p.stderr)
 records.append(dict(stage=name,exit_code=p.returncode,seconds=time.monotonic()-t,log_sha256=sha((p.stdout+p.stderr).encode())))
 if p.returncode:print(json.dumps(dict(stages=records,stderr=p.stderr[-3000:])));raise SystemExit(p.returncode)
for name,dig in pins.items():assert sha((crate/name).read_bytes())==dig, 'format changed frozen '+name
binary=root/'target/release/transport-economics'
record=dict(schema='hepta.wsp.transport-native-build.v1',stages=records,source_commit='6172ae83979017cc1513d21006acb738bdfd9f52',
 pinned_source=pins,additional_source_sha256=sha(extra.read_bytes()),binary_sha256=sha(binary.read_bytes()),
 native_sources_unchanged=True,economics_not_executed=True)
(root/'build.json').write_text(json.dumps(record,indent=2)+'\n')
print('BUILD',json.dumps(record))
print('FORMATTED',base64.b64encode(extra.read_bytes()).decode())

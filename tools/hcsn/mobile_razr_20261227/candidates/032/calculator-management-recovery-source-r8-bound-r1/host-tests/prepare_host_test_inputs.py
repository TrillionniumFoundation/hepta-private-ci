"""Restore only six hash-pinned HOST test sources; no phone or subprocess calls."""
import argparse,hashlib,json
from pathlib import Path
PINS=[
 {
  "source": "runtime-base-r1/controller/protocol/fresh_observation.py",
  "destination": "restored-parser/fresh_observation.py",
  "bytes": 27894,
  "sha256": "47918730fb16a8c35abadb24a10e43229ab5caf0b163f77e0118345f34e138e5"
 },
 {
  "source": "runtime-base-r1/controller/protocol/ui_common.py",
  "destination": "restored-parser/ui_common.py",
  "bytes": 419,
  "sha256": "06ce5cec1572437883d064c6e07cae69e92f53785339ddebf18d28285cd6901e"
 },
 {
  "source": "runtime-base-r1/controller/protocol/physical_power.py",
  "destination": "restored-parser/physical_power.py",
  "bytes": 11169,
  "sha256": "6455eb0e6c0d93d2d3902a30de1643eb21e12faaae84619c236a050f9890f872"
 },
 {
  "source": "runtime-base-r1/controller/ordinary_task_driver032_functional.py",
  "destination": "frozen-actual032/ordinary_task_driver032_functional.py",
  "bytes": 438214,
  "sha256": "7b3c3492db0511e944f1040745c71e294a091797abb6877905fdd485ee5b7f51"
 },
 {
  "source": "runtime-base-r1/controller/ordinary_explicit_readonly.py",
  "destination": "frozen-actual032/ordinary_explicit_readonly.py",
  "bytes": 98293,
  "sha256": "0372346dcae938940c3fc1a146074f75d62a25a738a7e7feccc0eb824ecb1fc3"
 },
 {
  "source": "runtime-base-r1/controller/deps/admission/CURRENT_DOMAIN_GUARD.py",
  "destination": "frozen-actual032/CURRENT_DOMAIN_GUARD.py",
  "bytes": 29368,
  "sha256": "fba419256355db3b1d76796ae233bf35f7c4a871f945e247f5df1a73bd6ec502"
 }
]
def main():
 p=argparse.ArgumentParser()
 p.add_argument('--root',type=Path,required=True)
 p.add_argument('--controller-root',type=Path,default=Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1'))
 a=p.parse_args();root=a.root.resolve()
 assert root.is_dir()and(root/'source/run_host_suite.py').is_file(),'new isolated test package must already be staged'
 collected=[]
 for r in PINS:
  src=a.controller_root/r['source'];b=src.read_bytes()
  assert(len(b),hashlib.sha256(b).hexdigest())==(r['bytes'],r['sha256']),str(src)
  collected.append((r,src,b))
 for name in('restored-parser','frozen-actual032'):(root/name).mkdir(mode=0o700,exist_ok=False)
 refs=[]
 for r,src,b in collected:
  dest=root/r['destination']
  with dest.open('xb')as f:f.write(b)
  refs.append({'source':str(src),'path':str(dest),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
 report={'schema':'hepta.calculator032.host-test-input-restore.v1','passed':True,'files':refs,'phone_calls':0,'h_calls':0,'source_executed':False}
 with(root/'INPUT-RESTORE.json').open('x')as f:json.dump(report,f,indent=2);f.write('\n')
 print(json.dumps(report))
if __name__=='__main__':main()

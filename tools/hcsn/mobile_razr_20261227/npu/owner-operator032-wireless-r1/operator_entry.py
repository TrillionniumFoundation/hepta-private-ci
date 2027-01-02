#!/usr/bin/env python3
"""Verified minimal032 overlay on frozen r3 helpers; root alone executes phone work."""
from pathlib import Path
import argparse,hashlib,json,runpy,stat,sys
BASE=Path('/home/qq/hepta-razr-d1b5e200-npu-groups-r1/instrumentation-owner-operator-source-r3')
BASE_SHA='260f63fefe2a8a80ccb4d5e6e1b5b242efe7278f9c525c2d4cd88a998fa15219'
HERE=Path('/home/qq/hepta-razr-d1b5e200-npu-groups-r1/instrumentation-owner-operator032-wireless-r1')
ENTRY={'prepare':'prepare_operator_input.py','install':'install_test_v3.py','run':'run_qualification.py','recover':'recover_owner.py','compare':'compare_instrumented_runs.py'}
def need(ok,why):
 if not ok:raise RuntimeError(why)
def read(path,expected):
 a=path.lstat();need(path.is_absolute()and path.resolve()==path and stat.S_ISREG(a.st_mode)and a.st_nlink==1,'canonical frozen source')
 raw=path.read_bytes();b=path.lstat()
 need(all(getattr(a,k)==getattr(b,k)for k in('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns'))and hashlib.sha256(raw).hexdigest()==expected,'exact unchanged source')
 return raw
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest-sha256',required=True);p.add_argument('entry',choices=tuple(ENTRY));p.add_argument('arguments',nargs=argparse.REMAINDER);a=p.parse_args()
 need(Path(__file__).resolve().parent==HERE,'fixed dedicated overlay');sys.dont_write_bytecode=True
 basis=json.loads(read(BASE/'SOURCE-MANIFEST.json',BASE_SHA))
 for row in basis['sources']:
  if str(row.get('path','')).endswith('.py'):
   path=Path(row['path']);need(path.parent==BASE and len(read(path,row['sha256']))==row['bytes'],'frozen r3 helper')
 manifest=json.loads(read(HERE/'SOURCE-MANIFEST.json',a.manifest_sha256))
 need(manifest['schema']=='hepta.numeric032.wireless-overlay.v1'and manifest['original_r3_manifest_sha256']==BASE_SHA and manifest['native_jni_sdk_or_test_apk_rebuilt']is False,'reviewed minimal overlay manifest')
 for row in manifest['sources']:
  path=HERE/row['name'];need(path.parent==HERE and len(read(path,row['sha256']))==row['bytes'],'reviewed overlay source')
 sys.path[:0]=[str(HERE),str(BASE)]
 import operator_common,qualification_contract
 need(Path(operator_common.__file__).resolve()==HERE/'operator_common.py'and Path(qualification_contract.__file__).resolve()==HERE/'qualification_contract.py','reviewed wireless/admission overlays')
 target=(BASE if a.entry=='compare'else HERE)/ENTRY[a.entry]
 arguments=a.arguments[1:]if a.arguments[:1]==['--']else a.arguments
 sys.argv=[str(target),*arguments];runpy.run_path(str(target),run_name='__main__')
if __name__=='__main__':main()

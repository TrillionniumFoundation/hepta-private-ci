#!/usr/bin/env python3
"""Pinned r3 entrypoints with only the r4 release-admission overlay."""
from pathlib import Path
import argparse,hashlib,json,runpy,stat,sys
BASE=Path('/home/qq/hepta-razr-d1b5e200-npu-groups-r1/instrumentation-owner-operator-source-r3')
MANIFEST_SHA='260f63fefe2a8a80ccb4d5e6e1b5b242efe7278f9c525c2d4cd88a998fa15219'
ENTRY={'prepare':'prepare_operator_input.py','install':'install_test_v3.py','run':'run_qualification.py',
       'recover':'recover_owner.py','compare':'compare_instrumented_runs.py'}

def need(ok,message):
 if not ok:raise RuntimeError(message)

def pinned(path,expected):
 before=path.lstat();need(path.is_absolute()and path.resolve()==path and stat.S_ISREG(before.st_mode)
  and before.st_nlink==1,'canonical frozen r3 source')
 raw=path.read_bytes();after=path.lstat()
 need(all(getattr(before,k)==getattr(after,k)for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns'))
  and hashlib.sha256(raw).hexdigest()==expected,'frozen r3 source changed')
 return raw

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('entry',choices=tuple(ENTRY));p.add_argument('arguments',nargs=argparse.REMAINDER)
 a=p.parse_args();here=Path(__file__).resolve().parent
 sys.dont_write_bytecode=True
 manifest=json.loads(pinned(BASE/'SOURCE-MANIFEST.json',MANIFEST_SHA));rows=manifest['sources']
 for row in rows:
  if str(row.get('path','')).endswith('.py'):
   need(Path(row['path']).parent==BASE,'reviewed r3 source directory')
   need(len(pinned(Path(row['path']),row['sha256']))==row['bytes'],'reviewed r3 source size')
 need(any(Path(row['path']).name==ENTRY[a.entry]for row in rows),'reviewed r3 entrypoint')
 sys.path[:0]=[str(here),str(BASE)]
 import qualification_contract
 need(Path(qualification_contract.__file__).resolve()==here/'qualification_contract.py','r4 admission overlay loaded')
 args=a.arguments[1:]if a.arguments[:1]==['--']else a.arguments
 sys.argv=[str(BASE/ENTRY[a.entry]),*args]
 runpy.run_path(str(BASE/ENTRY[a.entry]),run_name='__main__')

if __name__=='__main__':main()

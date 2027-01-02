#!/usr/bin/env python3
"""Read the completed N1 checker diagnostic once; no recovery or phone writes."""
import fcntl,hashlib,json,os,sys,types
from pathlib import Path
sys.dont_write_bytecode=True
ENTRY=Path('/home/qq/hepta-razr-7981e29f-production035-r1/recovery-r1/current034-r2/recover_n1_current034.py')
ENTRY_SHA='4140ef215fb2e65f608210d36df1228cb7eefc73b2fa9b1525307d0b39ef2bfc'
OUT=Path(__file__).resolve().parent/'run-r1'
EXPECTED='492b685c915a3719d384bfa014f0c66e9d3405a246280f4605c81e5c4f75500c'
def main():
 raw=ENTRY.read_bytes()
 assert hashlib.sha256(raw).hexdigest()==ENTRY_SHA
 e=types.ModuleType('fixed_completed_recovery_entry');e.__file__=str(ENTRY)
 exec(compile(raw,str(ENTRY),'exec'),e.__dict__)
 d,b,state,inputs,_=e.prepare()
 OUT.mkdir(exist_ok=False)
 report={'schema':'hepta.fixed-n1-checker-diagnostic-read.v1','passed':False,'inputs':inputs,'commands':[],
  'phone_file_writes':0,'physical_inputs':0,'components_started':0,'recovery_dispatched':False,'automatic_retry':False}
 fd=None;locked=False
 try:
  d.mutex();fd=os.open(d.LOCK,os.O_RDWR|os.O_NOFOLLOW)
  fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);locked=True
  p=d.Reader(b,state,fd,OUT,report);p.check()
  report['installed_before']=p.installed()
  old=d.READS
  try:
   d.READS=[('checker-output.txt',e.ATTEMPT+'checker-output.txt',8388608)]
   _,wire=p.run(d.ADB+['shell','-T',d.GUARD+'exec run-as '+d.PKG+' sh'],'completed-checker-output',d.private_script())
   rows=d.parse_frames(wire)
  finally:d.READS=old
  assert len(rows)==1 and rows[0]['present'] is True
  data=rows[0].pop('raw');assert hashlib.sha256(data).hexdigest()==EXPECTED
  dest=OUT/'checker-output.txt';e.put(dest,data);report['file']={**rows[0],'host_copy':e.ref(dest)}
  report['installed_after']=p.installed()
  assert report['installed_before']==report['installed_after']
  p.check();report['passed']=True
 except Exception as error:
  report['error']=type(error).__name__+': '+str(error)
 finally:
  if fd is not None:
   if locked:fcntl.flock(fd,fcntl.LOCK_UN)
   os.close(fd)
  report['phone_read_commands']=len(report['commands'])
  e.put(OUT/'RESULT.json',e.encoded(report))
 print(json.dumps({'passed':report['passed'],'result':e.ref(OUT/'RESULT.json'),'file':report.get('file'),'error':report.get('error')},ensure_ascii=False))
 return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())

#!/usr/bin/env python3
"""Correct only the helper push argv shape; preserve the failed r1 source and receipts."""
import ast,difflib,hashlib,json,os,sys
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1')
OLD=ROOT/'source-r1';NEW=ROOT/'source-r2'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def enc(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def need(x,s):
 if not x:raise RuntimeError(s)
def repl(t,a,b):
 need(t.count(a)==1,'unique delta '+a);return t.replace(a,b,1)
def write(p,b):
 with p.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 need(p.read_bytes()==b,'readback')
 return {'path':str(p),**pin(b)}
def ref(p):return {'path':str(p),**pin(p.read_bytes())}
def main():
 before=(OLD/'readonly_controller032.py').read_bytes()
 need(pin(before)=={'bytes':48547,'sha256':'5bbeb9acf4ab4217c0584cf908dd122b42522b9b969d0913b1962b79e6338644'},'frozen r1')
 text=before.decode()
 text=repl(text,"need(len(argv)==4 and argv[0]=='push'","need(len(argv)==3 and argv[0]=='push'")
 text=repl(text,"and argv[3]==remote+'/probe.dex'","and argv[2]==remote+'/probe.dex'")
 raw=text.encode();compile(raw,'readonly_controller032.py','exec')
 NEW.mkdir(mode=0o700);(NEW/'sessions').mkdir(mode=0o700)
 files=[write(NEW/'readonly_controller032.py',raw)]
 for name in ('APP-LAUNCH-POLICY.json','ordinary_explicit_readonly.py','qualify_readonly032.py'):
  files.append(write(NEW/name,(OLD/name).read_bytes()))
 for name in ('qualify_controls032.py','qualify_wireless032.py'):
  q=(OLD/name).read_text()
  if name=='qualify_controls032.py':
   q=repl(q,repr(pin(before)),repr(pin(raw)))
  else:
   node=next(n for n in ast.walk(ast.parse(q))if isinstance(n,ast.Assign)and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)and n.targets[0].id=='need_pin')
   q=repl(q,ast.get_source_segment(q,node),'need_pin='+repr(pin(raw)))
  files.append(write(NEW/name,q.encode()))
 files.append(write(NEW/'push-argv-r1-to-r2.patch',''.join(difflib.unified_diff(before.decode().splitlines(True),text.splitlines(True),
  fromfile='source-r1/readonly_controller032.py',tofile='source-r2/readonly_controller032.py')).encode()))
 report={'schema':'hepta.readonly032.source-preparation-r2.v1','passed':True,'phone_operations':0,'controller_main_executed':False,
  'parent_source_delivery':ref(ROOT/'SOURCE-DELIVERY.json'),'original_failed_qualification':ref(ROOT/'qualification-r1/FAILURE.json'),
  'entry':ref(NEW/'readonly_controller032.py'),'source_changes':['helper push argv length 4 to 3','helper destination argv index 3 to 2'],
  'all_other_entry_bytes_unchanged':True,'runtime_base_unchanged':True,'actual_apk_gate_not_rerun':True,
  'phone_idle_or_cleanup_claimed':False,'files':files}
 write(ROOT/'SOURCE-DELIVERY-r2.json',enc(report));print(json.dumps({'passed':True,'entry':report['entry']}))
if __name__=='__main__':main()

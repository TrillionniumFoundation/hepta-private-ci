#!/usr/bin/env python3
"""Replay the recorded HOST source build in a fresh isolated directory."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
OLD='/home/qq/hepta-razr-d1b5e200-controller030-r1/flight-g1-history-read-r1'
COLD='/home/qq/hepta-razr-final-e20-20261229/source-coldbuild020-r1/source/src/org/trillionnium/hepta/background'
def check(ok,msg):
 if not ok:raise RuntimeError(msg)
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def verify(row,path=None):
 p=Path(row['path']) if path is None else path
 b=p.read_bytes();check(len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256'],'input differs: '+str(p));return b
def main():
 a=argparse.ArgumentParser();a.add_argument('--source-root',required=True,type=Path);a.add_argument('--source-manifest-sha256',required=True);a.add_argument('--out',required=True,type=Path);args=a.parse_args()
 check(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize,'use python3 -I -B')
 src=args.source_root.resolve();out=args.out.absolute();check(not out.exists() and src not in out.parents,'fresh separate output required')
 raw=(src/'SOURCE-PINS.json').read_bytes();check(hashlib.sha256(raw).hexdigest()==args.source_manifest_sha256,'source manifest pin')
 manifest=json.loads(raw)
 for row in manifest['sources']+manifest['fixtures']:verify(row,src/row['relative_path'])
 ext=json.loads((src/'REPRODUCTION-INPUTS.json').read_bytes())
 for row in ext['files']:verify(row)
 out.mkdir(parents=True)
 result={'schema':'hepta.031.current-history-reproduction.v1','passed':False,'phone_operations':0,'git_operations':0,'commands':[]}
 try:
  for name in ['prepare_compile031.py','build_overlay031.py','test031.py']:
   original=src/'tools'/name;text=original.read_text();check(OLD in text,'original source root absent')
   text=text.replace(OLD,str(out)).replace(COLD,str(src/'baseline/org/trillionnium/hepta/background'))
   entry=out/('replay-'+name);entry.write_text(text)
   command=[sys.executable,'-I','-B',str(entry)]
   p=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=240)
   (out/(name+'.stdout')).write_bytes(p.stdout);(out/(name+'.stderr')).write_bytes(p.stderr)
   result['commands'].append({'source':pin(original),'argv':command,'exit_code':p.returncode})
   check(p.returncode==0,'replay failed: '+name)
  expected={'overlay-r1/hepta-actual030-current-history-candidate.jar':(8391089,'14682adaa11c387d432e02eefb3ba00b955bca69217317e660f6cce6ae644477'),'overlay-r1/hepta031-current-history-four-classes.jar':(80163,'4e9f78fb8ffa358dc7068ce303d712a26562758bc453edac8508e441f1957bb5')}
  result['outputs']=[]
  for name,(size,digest) in expected.items():
   item=pin(out/name);check((item['bytes'],item['sha256'])==(size,digest),'byte-exact reproduction failed');result['outputs'].append(item)
  tests=json.loads((out/'test-r3/RESULT.json').read_bytes());check(tests['passed'] is True,'regression failed')
  result['baseline']=json.loads(tests['commands'][1]['stdout'].splitlines()[0]);result['fixed']=json.loads(tests['commands'][2]['stdout'].splitlines()[0])
  for row in ext['files']:verify(row)
  result['passed']=True
 except Exception as e:result['error']=str(e)
 (out/'REPRODUCTION-RESULT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps(result,ensure_ascii=False));return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())

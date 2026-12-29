from pathlib import Path
import sys,hashlib,subprocess,os,json
def run(*a,cwd):return subprocess.check_output(a,cwd=cwd).decode()
def pin(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+bytes(1)+b).hexdigest()
if not __debug__:raise SystemExit("run without -O")
def project(folder,rev,out):
 assert run('git','rev-parse','HEAD',cwd=folder).strip()==rev
 names=['trnm-crypto-primitives','trnm-protocol','trnm-release-bundle']
 paths=['trillionnium/crates/'+k for k in names]+['config/pon/work-profile-v1.json','trillionnium/Cargo.toml','trillionnium/Cargo.lock']
 rows=run('git','ls-tree','-r','-z','HEAD','--',*paths,cwd=folder).split(chr(0))[:-1]
 records={}
 for row in rows:
  meta,name=row.split(chr(9),1)
  mode,kind,h=meta.split()
  f=folder/name
  assert f.is_file()and not f.is_symlink()and kind=='blob'
  raw=f.read_bytes()
  assert blob(raw)==h and mode==('100755' if f.stat().st_mode&0o111 else '100644')
  records[name]=[mode,h,len(raw),pin(raw)]
 assert len(records)==len(rows)and all(k in records for k in paths[-3:])
 payload=json.dumps(records,sort_keys=True,separators=(',',':')).encode()
 if not out.exists():
  with out.open('xb')as f:f.write(payload)
 assert out.read_bytes()==payload
 print('checked',rev,len(records),len(payload),pin(payload),sum(r[2]for r in records.values()),flush=True)

if __name__=='__main__':project(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]))
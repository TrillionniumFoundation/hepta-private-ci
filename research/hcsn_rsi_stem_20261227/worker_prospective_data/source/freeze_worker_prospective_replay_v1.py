"""Immutable preregistration, reading observer timing metadata but no outcomes."""
from pathlib import Path
import hashlib,json,os,stat,sys,time
sys.path.insert(0,'/home/alex/hcsn_stem49878/worker_observer_v1/code')
from worker_metadata_projection import project

def sha_file(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  before=os.fstat(f.fileno())
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
  after=os.fstat(f.fileno())
 assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
 return h.hexdigest()

def save(path,raw):
 with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 d=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY);os.fsync(d);os.close(d)

def main():
 os.umask(0o077);raw=sys.stdin.buffer.read(65537);assert len(raw)<=65536
 protocol=json.loads(raw);protocol_sha=hashlib.sha256(raw).hexdigest();out=Path(protocol['output_dir']);out.mkdir(parents=True,mode=0o700,exist_ok=True)
 if (out/'freeze_receipt.json').exists():
  receipt=json.loads((out/'freeze_receipt.json').read_text());assert receipt['protocol_sha256']==protocol_sha;print(json.dumps(receipt));return
 assert not (out/'protocol.json').exists(),'incomplete prior freeze must be reconciled explicitly'
 checked={}
 for name,info in protocol['models_frozen_before_cutoff'].items():
  h=sha_file(info['path']);assert h==info['sha256'],name+' artifact mismatch';checked[name]=h
 capture=Path(protocol['capture_dir']);assert not (capture/'summary.json').exists(),'capture has already ended'
 source=capture/'events.partial.jsonl';fd=os.open(source,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
 h=hashlib.sha256();count=0;complete_bytes=0;cut_seq=0;last_mono=0;first=None
 with os.fdopen(fd,'rb') as f:
  s=os.fstat(f.fileno());assert stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and s.st_size<=134217728
  remaining=s.st_size
  while remaining:
   line=f.readline(min(1048576,remaining));remaining-=len(line)
   if not line.endswith(b'\n'):break
   m,_,_=project(line,{'event','sequence','observer_monotonic_ns','observer_wall_unix_ns'})
   assert m['sequence']==cut_seq+1 and m['observer_monotonic_ns']>=last_mono
   if first is None:first=m;assert first['event']=='coverage_start'
   cut_seq=m['sequence'];last_mono=m['observer_monotonic_ns'];count+=1;complete_bytes+=len(line);h.update(line)
  z=os.fstat(f.fileno());assert (z.st_dev,z.st_ino)==(s.st_dev,s.st_ino) and z.st_size>=s.st_size
 assert count>=44 and first is not None
 assert time.monotonic_ns()<first['observer_monotonic_ns']+3500_000_000_000,'insufficient remaining prospective window'
 save(out/'protocol.json',raw)
 # Cutoff is sampled only after the fixed protocol and directory have fsynced.
 mono=time.monotonic_ns();wall=time.time_ns();assert mono>last_mono
 receipt={'schema':'hepta.worker.prospective-replay-freeze.v1','host':'pocket4','protocol_path':str(out/'protocol.json'),'protocol_sha256':protocol_sha,'freeze_monotonic_ns':mono,'freeze_wall_unix_ns':wall,'observer_sequence_exclusive_cutoff':cut_seq,'prefix_complete_records':count,'prefix_complete_bytes':complete_bytes,'prefix_complete_sha256':h.hexdigest(),'prefix_last_monotonic_ns':last_mono,'observer_start_monotonic_ns':first['observer_monotonic_ns'],'expected_capture_end_monotonic_ns':first['observer_monotonic_ns']+3600_000_000_000,'model_hashes_checked_before_freeze':checked,'observer_outcome_values_decoded_or_used':False,'old_worker_test_accessed':False,'cutoff_after_protocol_durable_write':True}
 save(out/'freeze_receipt.json',(json.dumps(receipt,indent=2)+'\n').encode());print(json.dumps(receipt))

if __name__=='__main__':main()

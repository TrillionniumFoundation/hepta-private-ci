"""Tiny owned ZIP only; exercise revised Reader/Writer/terminal closure, zero science payload."""
from pathlib import Path
import hashlib,io,json,os,resource,signal,sys,time,zipfile
ROOT=Path(__file__).resolve().parent
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def jb(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def main():
 os.umask(0o077);signal.alarm(20);resource.setrlimit(resource.RLIMIT_CPU,(10,12))
 resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
 start=time.monotonic();cpu=time.process_time()
 protocol_raw=(ROOT/'PROTOCOL_V2_DRAFT.json').read_bytes();protocol=json.loads(protocol_raw)
 for name,ident in protocol['source_files'].items():assert pin((ROOT/name).read_bytes())==ident
 dep=protocol['runtime_dependencies']['cp437'];assert pin(Path(dep['path']).read_bytes())=={k:dep[k] for k in ('bytes','sha256')}
 import diagnose
 from pinned_io import Reader,Writer
 from bounded_arithmetic import COUNTS
 assert 'encodings.cp437' in sys.modules and COUNTS=={}
 qroot=ROOT/'io_qualification_cas_v2';qroot.mkdir(mode=0o700,exist_ok=False)
 literal=b'own-io-qualification\n';memory=io.BytesIO()
 with zipfile.ZipFile(memory,'w',zipfile.ZIP_STORED) as z:z.writestr('assets/'+pin(literal)['sha256'],literal)
 raw=memory.getvalue();archive=qroot/'literal.zip'
 with archive.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 out=Writer(qroot/'output');scope=diagnose.Scope(archive,out.root,[ROOT/n for n in protocol['source_files']]+[Path(__file__).resolve()])
 sys.addaudithook(scope.hook)
 denied=[]
 for name in (str(qroot/'forbidden.txt'),dep['path'],str(out.root)):
  try:
   fd=os.open(name,os.O_RDONLY);os.close(fd)
  except PermissionError:denied.append(name)
  else:raise AssertionError('undeclared read unexpectedly admitted')
 manifest={'archive':pin(raw),'files':{'fixture.txt':pin(literal)}}
 reader=Reader(archive,manifest);body=reader.raw('fixture.txt');assert body==literal
 out.save('nested/literal.bin',body);reader.assert_stable();reader.close()
 out.json('RESULT.json',{'passed_reader':True,'negative_scope_checks':len(denied),'literal':pin(literal),
  'scientific_payloads':0,'Actor':0,'head':0,'fit':0,'DP':0,'PMF':0,'counts':dict(COUNTS),
  'source_protocol':pin(protocol_raw),'source_modules':protocol['source_files']})
 output_manifest=out.finish()
 terminal={'output_manifest':output_manifest,'total_bytes_including_terminal':0,'science_calls':0}
 for _ in range(10):
  b=jb(terminal);total=out.bytes+len(b)
  if total==terminal['total_bytes_including_terminal']:break
  terminal['total_bytes_including_terminal']=total
 else:raise ArithmeticError('terminal size fixed point')
 out.save('TERMINAL.json',b);diagnose.fsync_dir(out.root)
 assert (out.root/'nested/literal.bin').read_bytes()==literal
 actual=sum(p.stat().st_size for p in out.root.rglob('*') if p.is_file())
 assert actual==out.bytes==terminal['total_bytes_including_terminal']
 post={'passed':True,'source_protocol':pin(protocol_raw),'zero_scientific_payload':True,
  'counts':dict(COUNTS),'scope_denials':len(denied),'output_manifest':output_manifest,'output_total_bytes':actual,
  'CPU_seconds_after_fsync_and_readback':time.process_time()-cpu,'wall_seconds_after_fsync_and_readback':time.monotonic()-start,
  'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
 print(json.dumps(post),flush=True);signal.alarm(0)
if __name__=='__main__':main()

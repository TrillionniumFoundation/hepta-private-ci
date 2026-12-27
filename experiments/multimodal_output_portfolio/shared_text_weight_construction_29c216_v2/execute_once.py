"""Root-only single bounded subprocess; source review must be supplied first."""
from pathlib import Path
import hashlib,json,os,subprocess,time
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'root_actual_v2'
PYTHON='/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python'
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def save(name,value):
 raw=value if type(value) is bytes else (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
 with (OUT/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 d=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(d)
 finally:os.close(d)
 if (OUT/name).read_bytes()!=raw:raise IOError('Durable full root output')
 return pin(raw)
def main():
 review_path=ROOT/'ROOT_SOURCE_ADMISSION.json'
 review=json.loads(review_path.read_bytes())
 if review['source_review_passed'] is not True or review['source']!=pin((ROOT/'source.py').read_bytes()) or review['protocol']!=pin((ROOT/'PROTOCOL_ZH.md').read_bytes()):
  raise ValueError('Actual independent source review and fixed source pins required')
 OUT.mkdir(exist_ok=False)
 argv=[PYTHON,'-I','-B',str(ROOT/'source.py')]
 save('REQUEST.json',{'source_review':pin(review_path.read_bytes()),'argv':argv,'cwd':str(ROOT),'timeout_seconds':30,'auto_retry':False})
 start=time.monotonic();timed=False
 try:
  p=subprocess.run(argv,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30,check=False)
  code,stdout,stderr=p.returncode,p.stdout,p.stderr
 except subprocess.TimeoutExpired as e:code,stdout,stderr,timed=None,e.stdout or b'',e.stderr or b'',True
 normal={'exit_code':code,'timed_out':timed,'wall_seconds':time.monotonic()-start,
         'stdout':save('stdout.original',stdout),'stderr':save('stderr.original',stderr)}
 save('PROCESS.original.json',normal)
 run=ROOT/'first_reference_v2'
 if not (run/'RESULT.json').is_file() or not (run/'FILE_MANIFEST.json').is_file():
  save('ROOT_ADMISSION.json',{'passed':False,'normal':normal,'incomplete_outputs':True});return 1
 raw=(run/'RESULT.json').read_bytes();result=json.loads(raw)
 mfraw=(run/'FILE_MANIFEST.json').read_bytes();mf=json.loads(mfraw)
 checked=[];seen=set()
 for row in mf['members']:
  p=Path(row['path'])
  if p.is_absolute() or '..' in p.parts or row['path'] in seen:raise ValueError('Flat output namespace')
  seen.add(row['path']);actual=pin((run/p).read_bytes())
  if actual!={k:row[k] for k in ('bytes','sha256')}:raise ValueError('Output full member identity')
  checked.append(row)
 passed=(code==0 and not timed and stderr==b'' and result['execution_passed'] and result['error'] is None
         and result['source']==review['source'] and result['protocol']==review['protocol']
         and pin((ROOT/'source.py').read_bytes())==review['source']
         and pin((ROOT/'PROTOCOL_ZH.md').read_bytes())==review['protocol']
         and len(list(run.iterdir()))==len(checked)+1)
 admission={'passed':passed,'normal':normal,'result':pin(raw),'manifest':pin(mfraw),
            'full_members':checked,'candidate_correct_all_eight':result['candidate_correct_all_eight'],
            'new_candidate_reference_calls':result['counts']['reference_returns'],
            'original_model_codec_native_calls':0,'new_target_source_reads':0}
 save('ROOT_ADMISSION.json',admission)
 print(json.dumps({'passed':passed,'candidate_correct_all_eight':result['candidate_correct_all_eight'],
                   'result':pin(raw),'counts':result['counts'],'rows':result['rows']},sort_keys=True))
 return 0 if passed else 1
if __name__=='__main__':raise SystemExit(main())

import hashlib,json,os,pathlib,runpy,sys
root=pathlib.Path('/home/qq/.local/state/hepta-research/wsp601614-theta200m-20261218-v1')
protocol_sha='6a5b5502ec47a4703da41d559fe33761d9a64a12111d44aafaa25a26365bb8a1'
if len(sys.argv)!=2 or len(sys.argv[1])!=64 or any(c not in '0123456789abcdef' for c in sys.argv[1]):raise ValueError('required root review SHA')
review_sha=sys.argv[1]
rows=[
 ('SCIENCE_V2_WORKER_FROZEN.py','worker.py',24651,'0ee79d1a551fdb393e40085d49c5a0eda83ce832196a4d7f6a9c3b93a36545d8'),
 ('SCIENCE_V2_LAUNCHER_FROZEN.py','launch_once.py',3410,'51d9f06d6201a16aec7f225dc413a841d3b17589941576505b3edcb363a930dd'),
 ('SCIENCE_V2_PROTOCOL_FROZEN.json','SCIENTIFIC_PROTOCOL_FROZEN.json',8257,protocol_sha),
 ('scientific_run_v1/RESULT.json','V1_FAILED_RESULT_ORIGINAL.json',4895,'f2cb3ac323d3a709423389ced034152906d6c01675261d1331d87d9b52e49b3e')
]
payload=[]
for src,dest,size,h in rows:
 p=root/src
 if p.is_symlink() or not p.is_file():raise ValueError('source file type')
 before=p.stat();b=p.read_bytes();after=p.stat()
 if any(getattr(before,k)!=getattr(after,k) for k in ['st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns']) or len(b)!=size or hashlib.sha256(b).hexdigest()!=h:raise ValueError('source identity')
 payload.append((dest,b))
rp=root/'SCIENCE_V2_ROOT_EXECUTION_REVIEW.json'
if rp.is_symlink() or not rp.is_file() or rp.stat().st_size>65536:raise ValueError('root review type/extent')
review=rp.read_bytes()
if hashlib.sha256(review).hexdigest()!=review_sha:raise ValueError('root review identity')
payload.append(('ROOT_EXECUTION_REVIEW.json',review))
stage=root/'science_control_v2';stage.mkdir(mode=0o700)
for name,b in payload:
 with (stage/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
sys.argv=[str(stage/'launch_once.py'),protocol_sha,review_sha]
runpy.run_path(sys.argv[0],run_name='__main__')

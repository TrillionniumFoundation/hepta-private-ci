from pathlib import Path,PurePosixPath
import hashlib,json,os,stat,zipfile
B=Path(__file__).resolve().parents[1]
E=B/'extracted';S=B/'science_original';E.mkdir(exist_ok=False);S.mkdir(exist_ok=False)
report={'schema':'pft-indexed152-r2-byte-archive-custody-v1','run_id':53173533283,'archives':[],'scientific_execution':False,'tensor_numeric_decoding':False}
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def extract(path,dest):
 dest.mkdir(exist_ok=False)
 rec={'path':str(path.relative_to(B)),**pin(path.read_bytes()),'members':[]};report['archives'].append(rec)
 with zipfile.ZipFile(path) as z:
  names=z.namelist();assert len(names)==len(set(names)) and len(names)<=32768
  assert sum(i.file_size for i in z.infolist())<=160*(1<<20)
  for i in z.infolist():
   rel=PurePosixPath(i.filename);assert not rel.is_absolute() and '..' not in rel.parts and '\\' not in i.filename and not stat.S_ISLNK(i.external_attr>>16)
   target=dest/str(rel)
   if i.is_dir():target.mkdir(parents=True,exist_ok=True);continue
   data=z.read(i);target.parent.mkdir(parents=True,exist_ok=True)
   fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
   try:
    with os.fdopen(fd,'wb',closefd=False) as f:f.write(data);f.flush();os.fsync(fd)
   finally:os.close(fd)
   assert target.read_bytes()==data
   rec['members'].append({'path':i.filename,**pin(data),'crc32':format(i.CRC,'08x'),'CRC_verified_by_zip_read':True})
 rec['member_count']=len(rec['members']);rec['all_written_bytes_verified']=True
for a in sorted((B/'artifacts').glob('*.zip')):
 out=E/a.stem;extract(a,out)
 inner=out/'INDEXED_RESULTS_ARCHIVE.zip'
 if inner.exists():extract(inner,S/a.stem)
raw=(json.dumps(report,indent=2)+'\n').encode();p=B/'metadata/ARCHIVE_CUSTODY_V1.json'
with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
print(json.dumps({'archives':len(report['archives']),'members':[{'path':x['path'],'bytes':x['bytes'],'sha256':x['sha256'],'member_count':x['member_count']} for x in report['archives']],'receipt':pin(raw)}))

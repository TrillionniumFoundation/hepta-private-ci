"""Rebuild the exact original NPZ from this complete raw-part archive; no model or array loads."""
from pathlib import Path
import argparse,hashlib,json,os,stat,tempfile
def git_hash(data):
 return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
def verify_existing(path,m):
 if path.is_symlink() or not path.is_file():raise ValueError('existing destination is not a regular file')
 b=path.read_bytes()
 if len(b)!=m['original_bytes'] or hashlib.sha256(b).hexdigest()!=m['original_sha256'] or git_hash(b)!=m['original_git_blob_sha']:raise FileExistsError('destination exists with different bytes; refusing overwrite')
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('--output',type=Path)
 args=parser.parse_args()
 folder=Path(__file__).resolve().parent
 m=json.loads((folder/'MANIFEST.json').read_text(encoding='utf-8'))
 if m['schema']!='pft.exact-npz-ordered-raw-parts.v1' or m.get('all_remote_parts_verified') is not True:raise ValueError('archive is not marked complete')
 name=m['original_name']
 if Path(name).name!=name or name in ('','.', '..'):raise ValueError('invalid destination basename')
 output=args.output or folder.parent/name
 if output.exists():verify_existing(output,m);print(json.dumps({'complete':True,'already_exact':True,'output':str(output),'sha256':m['original_sha256']}));return
 if len(m['parts'])!=m['part_count'] or not 0<m['part_limit_bytes']<=524288:raise ValueError('invalid part policy')
 handle=tempfile.NamedTemporaryFile(prefix='.pft-part-rebuild-',dir=output.parent,delete=False)
 temp=Path(handle.name);sha=hashlib.sha256();gh=hashlib.sha1(b'blob '+str(m['original_bytes']).encode()+b'\0');offset=0
 try:
  with handle:
   for index,part in enumerate(m['parts']):
    if part['index']!=index or part['name']!='part-%05d.bin'%index or part['raw_offset']!=offset:raise ValueError('part order mismatch')
    path=folder/part['name'];st=path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:raise ValueError('part is not a regular single-link file')
    b=path.read_bytes()
    if not 0<len(b)<=m['part_limit_bytes'] or len(b)!=part['bytes'] or hashlib.sha256(b).hexdigest()!=part['sha256'] or git_hash(b)!=part['git_blob_sha']:raise ValueError('part identity mismatch')
    handle.write(b);sha.update(b);gh.update(b);offset+=len(b)
   handle.flush();os.fsync(handle.fileno())
  if offset!=m['original_bytes'] or sha.hexdigest()!=m['original_sha256'] or gh.hexdigest()!=m['original_git_blob_sha']:raise ValueError('reconstructed file identity mismatch')
  os.link(temp,output)
 finally:
  if temp.exists():temp.unlink()
 print(json.dumps({'complete':True,'output':str(output),'bytes':offset,'sha256':sha.hexdigest(),'git_blob_sha':gh.hexdigest(),'parts':m['part_count'],'model_loads':0,'array_members_read':0}))
if __name__=='__main__':main()

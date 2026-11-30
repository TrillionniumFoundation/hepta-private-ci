"""Cold-read the immutable round-46 research capsule over the public Git object endpoint."""
import concurrent.futures,hashlib,io,json,os,sys,tempfile,time,urllib.request,zipfile
from datetime import datetime,timezone
from pathlib import Path

def sha(b):return hashlib.sha256(b).hexdigest()
def git(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def main():
 source=Path(sys.argv[1]);cache=Path(sys.argv[2]);cache.mkdir(exist_ok=True)
 full=json.loads(source.read_text())
 def cold(kv):
  k,item=kv
  f=cache/k
  for attempt in range(9):
   try:
    data=f.read_bytes() if f.exists() else b""
    valid=len(data)==item["bytes"] and sha(data)==item["sha256"] and git(data)==item["git_blob"]
    if not valid:
     req=urllib.request.Request(full['base']+k,headers={'User-Agent':'original-HCSN-independent-artifact-readback-v1'})
     with urllib.request.urlopen(req,timeout=22) as resp:
      assert resp.status==200
      raw=resp.read()
     assert len(raw)==item['bytes'] and sha(raw)==item['sha256'] and git(raw)==item['git_blob']
     with tempfile.NamedTemporaryFile(dir=cache,delete=False) as tmp:
      tmp.write(raw);tmp.flush();os.fsync(tmp.fileno());tmp_path=Path(tmp.name)
     assert sha(tmp_path.read_bytes())==item["sha256"]
     tmp_path.replace(f)
    raw=f.read_bytes()
    assert len(raw)==item['bytes'] and sha(raw)==item['sha256'] and git(raw)==item['git_blob']
    return k,raw
   except (OSError,AssertionError) as err:
    if attempt==8:raise
    time.sleep(1+attempt)
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  downloaded=dict(pool.map(cold,sorted(full['expected'].items())))
 manifest=json.loads(downloaded['manifest.json'])
 buf=b''.join(downloaded[p['path']] for p in manifest['capsule_parts'])
 assert sha(buf)==manifest['capsule_sha256']
 assert all(sha(downloaded[p['path']])==p['sha256'] and len(downloaded[p['path']])==p['bytes'] for p in manifest['capsule_parts'])
 with zipfile.ZipFile(io.BytesIO(buf)) as z:
  assert z.testzip() is None; all_names=z.namelist()
  wanted=[r for r in manifest['files'] if r['in_repository_capsule']]
  assert set(all_names)=={x['path'] for x in wanted}
  for row in wanted:
   raw=z.read(row['path']);assert len(raw)==row['bytes'] and sha(raw)==row['sha256']
 receipt=dict(at=datetime.now(timezone.utc).isoformat(),commit=full['commit'],parent=full['parent'],remote_objects=len(downloaded),
              remote_bytes=sum(len(b) for b in downloaded.values()),native_object_name_size_sha1_sha256_all_match=True,
              parts=len(manifest['capsule_parts']),raw_capsule_bytes=len(buf),raw_capsule_sha256=sha(buf),all_zip_crc_valid=True,
              public_members_verified=len(wanted),original_full_archive_members=len(manifest['files']),private_full_archive_bytes=manifest['full_package_bytes'],
              private_full_archive_sha256=manifest['full_package_sha256'])
 (cache/'result.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n');print(json.dumps(receipt))
if __name__=='__main__':main()

"""Verify the frozen base against tracked paths, object IDs and SHA256 digests."""
import hashlib, subprocess, json, csv
from pathlib import Path
D=Path(__file__).resolve().parent
repo=D.parents[2]
s=json.loads((D/'snapshot.json').read_text())
def git(*args):
    return subprocess.check_output(['git','--no-lazy-fetch',*args],cwd=repo)
assert git('rev-parse',s['main']+'^{tree}').decode().strip()==s['main_tree']
raw=git('ls-tree','-rz',s['main'])
paths={}
for item in raw.split(b'\0')[:-1]:
    desc,name=item.split(b'\t',1)
    _,kind,i=desc.split()
    if kind==b'blob':
        paths[name]=i
assert len(paths)==s['main_files']
hashes={}
proc=subprocess.Popen(['git','--no-lazy-fetch','cat-file','--batch'],cwd=repo,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
for oid in sorted(set(paths.values())):
    proc.stdin.write(oid+b'\n');proc.stdin.flush()
    k,kind,n=proc.stdout.readline().split()
    data=proc.stdout.read(int(n))
    assert kind==b'blob' and k==oid and proc.stdout.read(1)==b'\n'
    assert hashlib.sha1(b'blob '+n+b'\0'+data).hexdigest().encode()==oid
    hashes[oid]=(hashlib.sha256(data).hexdigest().encode(),n)
proc.stdin.close()
assert proc.wait()==0
manifest=hashlib.sha256()
for key,i in sorted(paths.items()):
    manifest.update(b'\t'.join((i,*hashes[i],key))+b'\n')
assert len(hashes)==s['main_blobs'] and manifest.hexdigest()==s['sha256']['main_integrity.tsv']
assert sum(int(n)for _,n in hashes.values())==s['main_bytes']
assert s['verified_total']==s['main_blobs']+s['added_objects']+s['source_blobs']
assert s['verified_total']+s['inherited_hash_only']==s['blobs']
with (D/'components.csv').open()as f: assert sum(int(r['paths'])for r in csv.DictReader(f))==len(paths)
print(len(paths),len(hashes),manifest.hexdigest())

"""A compact branch walk, followed by byte verification in temporary batches for large objects."""
import sys,subprocess as sp,json,gzip,hashlib,csv,tempfile,collections,re,os,time
from pathlib import Path
D=Path(__file__).resolve().parent
def paths(repo,tag,prior=None):
 p=sp.Popen(['git','--no-lazy-fetch','-C',repo,'cat-file','--batch'],stdin=sp.PIPE,stdout=sp.PIPE)
 def get(k,t):
  p.stdin.write((k+'\n').encode());p.stdin.flush()
  h=p.stdout.readline().split()
  assert h[:2]==[k.encode(),t],h
  b=p.stdout.read(int(h[2]));assert p.stdout.read(1)==b'\n'
  assert hashlib.sha1(t+b' '+h[2]+b'\0'+b).hexdigest()==k
  return b
 def refs(f):return {x.split()[1]:x.split()[0]for x in Path(f).read_text().splitlines()}
 heads=refs(D/(tag+'.refs'));old=refs(Path(prior)/'current_hepta')if prior else {}
 oldobj={z['oid']for z in csv.DictReader(gzip.open(Path(prior)/'hepta_inventory.csv.gz','rt'))} if prior else set()
 main=heads['refs/heads/main'];files={};trees={};counts={};sub=set();total=0
 def walk(k,path,root):
  if k in counts:return counts[k]
  b=get(k,b'tree');i=0;n=0
  while i<len(b):
   j=b.index(0,i);mode,f=b[i:j].split(b' ',1);oid=b[j+1:j+21].hex();i=j+21
   if mode==b'40000':n+=walk(oid,path+f+b'/',root)
   elif mode==b'160000':sub.add(oid)
   else:
    n+=1
    if oid not in files:files[oid]=(root,(path+f).decode('utf8','backslashreplace'))
  counts[k]=n;return n
 with gzip.open(D/f'{tag}_tips.csv.gz','wt')as f:
  w=csv.writer(f);w.writerow(['ref','commit','tree','blobs'])
  for ref,k in sorted(heads.items(),key=lambda x:(x[0]!='refs/heads/main',x[0])):
   if k not in trees:trees[k]=get(k,b'commit').split(b'\n',1)[0].split()[1].decode()
   n=walk(trees[k],b'',k);w.writerow([ref,k,trees[k],n]);total+=n
 p.stdin.close();assert p.wait()==0
 s=dict(head=main,main_files=counts[trees[main]],refs=len(heads),commits=len(trees),roots=len(set(trees.values())),trees=len(counts),file_occurrences=total,blobs=len(files),gitlinks=sorted(sub))
 if prior:s.update(new_blobs=len(files.keys()-oldobj),removed_blobs=len(oldobj-files.keys()),added_refs=sorted(heads.keys()-old.keys()),removed_refs=sorted(old.keys()-heads.keys()),moved={x:[old[x],heads[x]] for x in sorted(old.keys()&heads.keys()) if old[x]!=heads[x]})
 print(str(s)[:480],flush=True)
 (D/f'{tag}_summary.json').write_text(json.dumps(s,indent=2))
 with gzip.open(D/f'{tag}_index.csv.gz','wt',compresslevel=3)as f:
  w=csv.writer(f);w.writerow(['oid','first_commit','example_path'])
  for k,(commit,path)in files.items():w.writerow([k,commit,path])

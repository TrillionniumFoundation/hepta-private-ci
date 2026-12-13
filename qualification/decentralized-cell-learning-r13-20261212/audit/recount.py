"""Rebuild the branch census and verify immutable Git bytes against prior manifests."""
import os,sys,hashlib,gzip,csv,json,subprocess as sp
from pathlib import Path
from collections import Counter
D=Path(__file__).resolve().parent
tag,repo,old=sys.argv[1:4];old=Path(old); git=['git','--no-lazy-fetch','-C',repo]
def rows(f):
 with (gzip.open(f,'rt') if f.suffix=='.gz' else f.open()) as fd:yield from csv.DictReader(fd)
def cmd(*args):return sp.check_output(git+list(args))
def refs(f):return dict((k,v)for v,k in (l.split()for l in f.read_text().splitlines()))
current=refs(D/(tag+'.refs'));prior=refs(old/(tag+'.refs'))
if '--walk' in sys.argv:
 import walk
 walk.D=D
 walk.paths(repo,tag)
before={x['git']:(int(x['bytes']),x['sha256'])for x in rows(old/(tag+'_digests.csv.gz'))}
live={x['oid']:(x['first_commit'],x['example_path'])for x in rows(D/(tag+'_index.csv.gz'))}
main=current['refs/heads/main'];paths={}
for record in cmd('ls-tree','-rz',main).split(b'\0')[:-1]:
 h,p=record.split(b'\t',1);paths[p.decode()]=h.split()[2].decode()
need=set(live)-set(before)
check=need|{k for p,k in paths.items() if tag=='hepta' or not p.startswith('evidence/')}
if '--fetch' in sys.argv:
 get=sorted(need)
 for j in range(0,len(get),250):
  sp.run(['git','-C',repo,'-c','fetch.negotiationAlgorithm=noop','-c','gc.auto=0','fetch','--refetch','--no-tags','--no-write-fetch-head','--no-auto-maintenance','--stdin','origin'],input=''.join(x+'\n' for x in get[j:j+250]).encode(),check=True)
print(tag,len(live),len(need),len(check),flush=True)
proc=sp.Popen(git+['cat-file','--batch'],stdin=sp.PIPE,stdout=sp.PIPE)
counts=Counter()
def verify(k):
 proc.stdin.write((k+'\n').encode());proc.stdin.flush();head=proc.stdout.readline().split()
 assert head[:2]==[k.encode(),b'blob'],head
 a=hashlib.sha1(b'blob '+head[2]+b'\0');b=hashlib.sha256();n=int(head[2]);rem=n
 while rem:
  z=proc.stdout.read(min(rem,1<<20));assert z;a.update(z);b.update(z);rem-=len(z)
 assert a.hexdigest()==k and proc.stdout.read(1)==b'\n'
 if k in before:assert before[k]==(n,b.hexdigest())
 return n,b.hexdigest()
with gzip.open(D/(tag+'_digests.csv.gz'),'wt',compresslevel=3)as f,(D/(tag+'_new.csv')).open('w') as g:
 w,v=csv.writer(f),csv.writer(g,lineterminator='\n')
 for t in w,v:t.writerow(['git','bytes','sha256','check','tip','example_path'])
 for k,(c,p)in live.items():
  n,s=verify(k) if k in check else before[k]
  flag='R13' if k in check else 'prior'
  a=[k,n,s,flag,c,p];w.writerow(a)
  if k in need:v.writerow(a)
  counts['bytes']+=n;counts[flag]+=1;counts[flag+'_bytes']+=n
proc.stdin.close();assert proc.wait()==0
with gzip.open(D/(tag+'_main.csv.gz'),'wt')as f:
 w=csv.writer(f);w.writerow(['path','git','verified'])
 for p,k in paths.items():w.writerow([p,k,'R13' if k in check else 'prior'])
ch=cmd('diff','--name-only','--no-renames',prior['refs/heads/main'],main).decode().splitlines()
data=dict(json.loads((D/(tag+'_summary.json')).read_text()),**counts,main_fresh=sum(k in check for k in paths.values()),main_changes=ch,added=len(need),removed=len(set(before)-set(live)),new_refs=len(current.keys()-prior.keys()),lost_refs=len(prior.keys()-current.keys()),changed_refs=sum(current[n]!=prior[n]for n in current.keys()&prior.keys()))
print(data);(D/(tag+'_results.json')).write_text(json.dumps(data,indent=2))

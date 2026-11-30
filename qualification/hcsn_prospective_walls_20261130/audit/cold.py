"""Cold byte-level census of a frozen Git advertisement on a separate full mirror."""
import argparse
from collections import Counter
import datetime
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

MARKER=re.compile(rb'hcsn|hepta continuous spiking|he[-_ ]xiong|continuous[-_ ]free[-_ ]boundary|rollover risk and credit risk',re.I)
TOPICS={name:re.compile(pattern,re.I) for name,pattern in {
    'free_boundary':rb'free[-_ ]boundar|smooth[-_ ]past|value[-_ ]matching',
    'biological_dynamics':rb'first[-_ ]passage|integrate[-_ ]and[-_ ]fire|refractory|spike[-_ ]tim',
    'weight_edit':rb'AlphaEdit|StableEdit|weight[-_ ]edit|model[-_ ]edit|direct[-_ ]weight',
    'sequence_models':rb'spiking neural|spiking network|\btransformers?\b|multimodal encoder',
}.items()}
LFS=b'version https://git-lfs.github.com/spec/v1'

def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def tojson(p,v):tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n');tmp.replace(p)
def sha(b):return hashlib.sha256(b).hexdigest()
def lines(ids):return b''.join(i+b'\n' for i in sorted(ids))
def call(repo,*args,data=None):
    return subprocess.check_output(['git','-C',str(repo),*args],input=data)
def read_ref(p):
    return {name.decode():oid for oid,name in (r.split(b'\t') for r in p.read_bytes().splitlines())}
def make_file(path,payload):
    tmp=path.with_suffix('.tmp');tmp.write_bytes(payload);tmp.replace(path)
def open_gzip(p):
    return gzip.GzipFile(filename=str(p),mode='wb',compresslevel=4,mtime=0)
def graph(repo,roots,flag=None):
    args=['rev-list','--no-object-names','--objects']
    if flag:args.append(flag)
    return set(call(repo,*args,'--stdin',data=lines(roots)).splitlines())

def read_bodies(repo,ids,consumer):
    with tempfile.TemporaryFile() as req:
        req.write(lines(ids));req.seek(0)
        proc=subprocess.Popen(['git','-C',str(repo),'cat-file','--batch'],stdin=req,stdout=subprocess.PIPE)
        try:
            for oid in sorted(ids):
                hdr=proc.stdout.readline().split()
                if len(hdr)!=3 or hdr[0]!=oid:raise ValueError(('missing captured object',oid,hdr))
                _,typ,count=hdr;n=int(count);raw=proc.stdout.read(n);assert len(raw)==n and proc.stdout.read(1)==b'\n'
                g=hashlib.sha1(typ+b' '+count+b'\0');g.update(raw)
                if g.hexdigest().encode()!=oid:raise ValueError('Git object identity mismatch')
                consumer(oid,typ,raw)
        finally:
            proc.stdout.close()
            if proc.wait():raise RuntimeError('git cat-file incomplete')

def prefix_mask(raw):
    return int(MARKER.search(raw) is not None)
def bodyrow(oid,kind,raw):
    if kind!=b'blob':raise ValueError('unexpected body type')
    text=b'\0' not in raw
    return b'\t'.join((oid,str(len(raw)).encode(),sha(raw).encode(),str(int(text)).encode(),str(prefix_mask(raw) if text else 0).encode()))+b'\n'

def run(args):
    os.environ.update(GIT_TERMINAL_PROMPT='0',LC_ALL='C',GIT_NO_LAZY_FETCH='1');home=args.root.resolve();run=home/args.run
    home.mkdir(parents=True,exist_ok=True);run.mkdir(exist_ok=True)
    if (run/'COMPLETE.json').exists():print('verified snapshot already complete');return
    lock=(home/'audit.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    repo=home/'mirror.git';state=run/'progress.json';begin=time.perf_counter()
    def progress(stage,**kwargs):tojson(state,dict(stage=stage,utc=utc(),elapsed_seconds=time.perf_counter()-begin,**kwargs));print(utc(),stage,kwargs,flush=True)
    try:
        ad=run/'ls-remote.tsv'
        if not repo.exists():
            if not args.small_test and shutil.disk_usage(home).free<64*(1<<30):raise OSError('less than 64 GiB to initialize full private mirror')
            subprocess.run(['git','init','--bare','-q',str(repo)],check=True)
            call(repo,'remote','add','origin',args.url);call(repo,'config','gc.auto','0');call(repo,'config','pack.threads','2')
            call(repo,'config','fetch.writeCommitGraph','false')
        if call(repo,'config','--get','remote.origin.url').decode().strip()!=args.url:raise ValueError('mirror URL mismatch')
        if not ad.exists():
            progress('capturing full advertised refs')
            make_file(ad,call(repo,'-c','credential.helper=','ls-remote','origin'))
        refs=read_ref(ad);seeds=set(refs.values());ad_sha=sha(ad.read_bytes())
        synced=run/'sync.done'
        if not synced.exists() or synced.read_text().strip()!=ad_sha:
            progress('fetch complete object bodies without filters',advertised=len(refs),free_bytes=shutil.disk_usage(home).free)
            with (run/'fetch.log').open('ab') as f:
                cmd=['git','-C',str(repo),'-c','credential.helper=','fetch','--progress','--no-tags','--no-auto-maintenance','--no-write-fetch-head','origin','+refs/*:refs/upstream/*']
                subprocess.run(cmd,stdout=f,stderr=f,check=True)
            missing=[o for o,t in zip(sorted(seeds),call(repo,'cat-file','--batch-check=%(objecttype)',data=lines(seeds)).splitlines(),strict=True) if t.endswith(b' missing')]
            for k in range(0,len(missing),400):
                call(repo,'-c','credential.helper=','fetch','--no-tags','--no-auto-maintenance','--no-write-fetch-head','--stdin','origin',data=lines(missing[k:k+400]))
            make_file(run/'sync.done',(ad_sha+'\n').encode())
        progress('enumerate captured graph',ref_count=len(refs))
        metadata=graph(repo,seeds,'--filter=blob:none');all_objects=graph(repo,seeds)
        roots=set(call(repo,'cat-file','--batch-check=%(objectname)',data=lines({o+b'^{tree}' for o in seeds})).splitlines())
        assert roots<=metadata
        tips=graph(repo,roots)-metadata;blobs=all_objects-metadata;assert tips<=blobs
        branches=Counter('peeled' if n.endswith('^{}') else 'branch' if n.startswith('refs/heads/') else 'tag' if n.startswith('refs/tags/') else 'pr_'+n.rsplit('/',1)[-1] if n.startswith('refs/pull/') else 'other' for n in refs)
        main={}
        for ent in call(repo,'ls-tree','-rz',refs['HEAD'].decode()).rstrip(b'\0').split(b'\0'):
            hdr,path=ent.split(b'\t',1);_,typ,oid=hdr.split()
            if typ==b'blob':main.setdefault(oid,[]).append(os.fsdecode(path))
        hmeta=hashlib.sha256();types=Counter();gitlinks=set();nmeta=0
        with open_gzip(run/'metadata.tsv.gz') as ledger:
            def save_meta(oid,typ,raw):
                nonlocal nmeta
                row=b'\t'.join((oid,typ,str(len(raw)).encode(),sha(raw).encode()))+b'\n';ledger.write(row);hmeta.update(row);types[typ.decode()]+=1;nmeta+=1
                if typ==b'tree' and b'160000 ' in raw:
                    i=0
                    while i<len(raw):
                        mode_end=raw.index(b' ',i);z=raw.index(b'\0',mode_end);target=raw[z+1:z+21]
                        if raw[i:mode_end]==b'160000':gitlinks.add(target.hex())
                        i=z+21
                if nmeta%100000==0:progress('SHA1 and SHA256 metadata',verified=nmeta,total=len(metadata))
            read_bodies(repo,metadata,save_meta)
        del metadata,all_objects
        hashes={k:hashlib.sha256() for k in ('history','tips','main')};stats={k:Counter() for k in hashes};topics=Counter();main_topics={};external={};main_original={}
        with open_gzip(run/'history.tsv.gz') as hist,open_gzip(run/'tips.tsv.gz') as tip,open_gzip(run/'topics.tsv.gz') as topic_ledger:
            def save_blob(oid,typ,raw):
                row=bodyrow(oid,typ,raw);istext=row.rsplit(b'\t',2)[1]==b'1';marker=row.endswith(b'\t1\n')
                hist.write(row)
                if oid in tips:tip.write(row)
                for k in ('history',*(('tips',) if oid in tips else ()),*(('main',) if oid in main else ())):
                    hashes[k].update(row);stats[k]['distinct']+=1;stats[k]['bytes']+=len(raw);stats[k]['hcsn_marker_objects']+=int(marker)
                if oid in main:main_original[oid]=row
                if istext:
                    if raw.startswith(LFS) and len(raw)<4096:
                        external[oid.decode()]=raw.decode(errors='replace')
                    flags=[k for k,rx in TOPICS.items() if rx.search(raw)]
                    for k in flags:topics[k]+=1
                    if flags or marker:
                        topic_ledger.write(oid+b'\t'+','.join(flags+(['hcsn'] if marker else [])).encode()+b'\n')
                        if oid in main:
                            for path in main[oid]:main_topics[path]=flags+(['hcsn'] if marker else [])
                n=stats['history']['distinct']
                if n%10000==0:progress('SHA1 and SHA256 historical file bodies',verified=n,total=len(blobs),verified_bytes=stats['history']['bytes'])
            read_bodies(repo,blobs,save_blob)
        def recheck(oid,typ,raw):assert bodyrow(oid,typ,raw)==main_original[oid]
        read_bodies(repo,main,recheck)
        tojson(run/'main_topics.json',main_topics);tojson(run/'external_payloads.json',dict(lfs_objects=external,gitlink_commits=sorted(gitlinks)))
        receipt=dict(advertisement_file_time_utc=datetime.datetime.fromtimestamp(ad.stat().st_mtime,datetime.timezone.utc).isoformat(),advertisement_sha256=ad_sha,origin=args.url,ref_lines=len(refs),ref_classes=branches,main=refs['HEAD'].decode(),root_trees=len(roots),metadata_by_type=types,metadata_row_sha256=hmeta.hexdigest(),
             history={**stats['history'],'row_sha256':hashes['history'].hexdigest()},tip={**stats['tips'],'row_sha256':hashes['tips'].hexdigest()},main_body_recheck={**stats['main'],'paths':sum(map(len,main.values())),'row_sha256':hashes['main'].hexdigest()},
             full_cold_payload_rehash=True,additional_topic_counts=topics,lfs_pointers=len(external),gitlink_targets=len(gitlinks),elapsed_seconds=time.perf_counter()-begin,completed_at=utc())
        tojson(run/'COMPLETE.json',receipt);progress('complete',historical_bodies=stats['history']['distinct'],bytes=stats['history']['bytes'])
    except BaseException as err:
        progress('failed',type=type(err).__name__,error=str(err)[:900]);raise
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--url',required=True);p.add_argument('--run',required=True);p.add_argument('--small-test',action='store_true')
    run(p.parse_args())

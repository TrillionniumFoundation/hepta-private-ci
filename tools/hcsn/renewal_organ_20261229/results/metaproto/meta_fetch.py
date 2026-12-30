"""Fetch the author's public text files. No account, no third-party executable.
Do not execute any downloaded artifact. Only allow official expected paths."""
from pathlib import Path
import concurrent.futures,hashlib,json,os,re,sys,tempfile,time,urllib.request
AUTHOR='https://raw.githubusercontent.com/yuyuz/MetaQA/b1e69733b9ff5e274c8f83cd32e75f030a7a112d/'
BLOB='f666947b4a1776af8c5683e0714c076047349d60'
def need(x):
    if not x:raise ValueError('metadata or source mismatch')
def sha(b):return hashlib.sha256(b).hexdigest()
def catalogue(raw):
 text=raw.decode()
 m=re.search(r"""_DRIVE_ivd(?:['"]\])?\s*=\s*'([^']*)'""",text)
 need(m)
 src=re.sub(r'\\x([0-9a-fA-F]{2})',lambda x:chr(int(x[1],16)),m[1])
 s=json.loads(src)
 out={}
 for rec in s[0]:
  if len(rec)<4 or type(rec[2])!=str or not re.fullmatch(r'[a-zA-Z0-9_.\-]{1,70}',rec[2]):continue
  i=rec[0];name=rec[2];mime=rec[3]
  keys=[v for v in rec if type(v)==str and re.fullmatch(r'0-[A-Za-z0-9_-]{18,30}',v)]
  need(len(keys)<=1)
  out[name]=dict(id=i,folder=mime.endswith('.folder'),size=rec[13] if len(rec)>13 else None,key=keys[0]if keys else '')
 return out
def url(q):
 return ('https://drive.google.com/drive/folders/'+q['id']+'?'if q['folder']else 'https://drive.usercontent.google.com/download?id='+q['id']+'&export=download&')+('resourcekey='+q['key']if q['key']else'')

def get_public_folder(u):
    need(u.startswith('https://drive.google.com/drive/folders/'))
    with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=50)as stream:
        b=stream.read(3000000)
    return catalogue(b)
def tree():
    with urllib.request.urlopen(AUTHOR+'README.md',timeout=45)as stream:data=stream.read(50000)
    need(hashlib.sha1(b'blob '+str(len(data)).encode()+b'\x00'+data).hexdigest()==BLOB)
    u=re.search(r'https://drive.google.com/drive/folders/[^)]+',data.decode())[0]
    items=get_public_folder(u);out={}
    for hop in ('1-hop','2-hop','3-hop','entity'):
        for k,row in get_public_folder(url(items[hop])).items():
            if row['folder']and k in ('vanilla','ntm','audio'):
                for name,rec in get_public_folder(url(row)).items():out[hop+'/'+k+'/'+name]=rec
            elif not row['folder']:out[hop+'/'+k]=row
    for k in ('kb.txt','README.txt','LICENSE.txt'):out[k]=items[k]
    return out
def names():
    keys=['kb.txt','README.txt','LICENSE.txt','entity/kb_entity_dict.txt']
    for h in range(1,4):
        for split in ('train','dev','test'):
            keys+=[f'{h}-hop/{kind}/qa_{split}.txt'for kind in ('vanilla','ntm')]
            keys.append(f'{h}-hop/qa_{split}_qtype.txt')
    return keys
def acquire(base,name,spec,max_bytes=32_000_000,attempts=6):
    need(name in names()or re.fullmatch(r'[123]-hop/audio/(qa_(dev|test)\.npz|audio_mp3\.tar\.gz)',name))
    p=base/name;n=int(spec['size'])
    need(not spec['folder'] and 0<n<=max_bytes)
    p.parent.mkdir(exist_ok=True,parents=True)
    if p.is_file():
        need(p.stat().st_size==n)
        return [name,n,sha(p.read_bytes())]
    dest=p.with_suffix(p.suffix+'.part')
    problem='partial'
    for trial in range(attempts):
        offset=dest.stat().st_size if dest.exists()else 0
        need(offset<=n)
        if offset==n:break
        headers={'User-Agent':'Mozilla/5.0','Accept-Encoding':'identity'}
        if offset:headers['Range']=f'bytes={offset}-{n-1}'
        try:
            req=urllib.request.Request(url(spec),headers=headers)
            with urllib.request.urlopen(req,timeout=48)as h:
                need(h.headers.get_content_type()not in ('text/html','application/xhtml+xml'))
                if h.status==206:
                    a=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',h.headers.get('Content-Range',''))
                    need(a and int(a[1])==offset and int(a[2])<n and int(a[3])==n)
                else:
                    need(h.status==200)
                    if offset:
                        with dest.open('rb')as prev:
                            for chunk in iter(lambda:prev.read(65536),b''):need(h.read(len(chunk))==chunk)
                with dest.open('ab')as f:
                    while offset<n:
                        data=h.read(min(65536,n-offset))
                        if not data:break
                        f.write(data);offset+=len(data)
            if offset==n:break
        except Exception as exc:
            problem=type(exc).__name__+'_'+str(getattr(exc,'code',''))
            if getattr(exc,'code',0)in (401,403,404):break
            time.sleep(min(4,trial+1))
    if not dest.is_file()or dest.stat().st_size!=n:return [name,'incomplete',problem]
    dest.rename(p)
    return [name,n,sha(p.read_bytes())]
def text_files(base,records):
    with concurrent.futures.ThreadPoolExecutor(max_workers=3)as pool:
        return list(pool.map(lambda key:acquire(base,key,records[key]),names()))

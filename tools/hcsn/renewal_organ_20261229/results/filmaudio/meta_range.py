"""Anonymous, bounded byte-range probes of the public audio resources only.
No speech playback, extraction to disk, pickle loading, or model inference."""
import concurrent.futures,hashlib,struct,zlib,re,urllib.request
from meta_fetch import url,need

from html.parser import HTMLParser
from urllib.parse import urlencode,urlsplit

class LargePublicFile(HTMLParser):
    """Accept only the author's ordinary anonymous download prompt on the
    same Google host. No sessions, credentials, executable content or uploads."""
    def __init__(self):
        super().__init__()
        self.form=None;self.fields=[];self.confirm=False;self.within=False
    def handle_starttag(self,tag,pairs):
        x=dict(pairs)
        if tag=='form':
            need(self.form is None and x.get('method','get').lower()=='get')
            self.form=x['action'];self.within=True
            u=urlsplit(self.form)
            need(u.scheme=='https'and u.netloc=='drive.usercontent.google.com'and u.path=='/download')
        if self.within and tag=='input':
            need(x.get('type')in ('submit','hidden'))
            if x.get('type')=='submit':self.confirm=x.get('value')=='Download anyway'
            elif 'name'in x:self.fields.append((x['name'],x.get('value','')))
    def handle_endtag(self,tag):
        if tag=='form':self.within=False
    def destination(self,meta):
        need(self.confirm and ('id',meta['id'])in self.fields)
        return self.form.split('?')[0]+'?'+urlencode(self.fields)

def section(meta,offset,length):
    n=int(meta['size'])
    need(0<=offset<offset+length<=n and length<=2000000)
    req=urllib.request.Request(url(meta),headers={'User-Agent':'Mozilla/5.0','Accept-Encoding':'identity','Range':f'bytes={offset}-{offset+length-1}'})
    h=urllib.request.urlopen(req,timeout=45)
    if h.headers.get_content_type()in ('text/html','application/xhtml+xml'):
        with h:doc=h.read(200000).decode()
        if 'too large'not in doc and 'scan this file'not in doc:return None
        prompt=LargePublicFile();prompt.feed(doc)
        req=urllib.request.Request(prompt.destination(meta),headers=req.headers)
        h=urllib.request.urlopen(req,timeout=45)
    with h:
        if h.headers.get_content_type()in ('text/html','application/xhtml+xml'):return None
        need(h.status==206 and h.headers.get('Content-Range')==f'bytes {offset}-{offset+length-1}/{n}')
        data=h.read(length+1);need(len(data)==length)
        return data
def one(item):
    path,v=item
    report={'path':path,'size':v['size']}
    try:
        raw=section(v,0,65536)
        if raw is None:return dict(report,status='html_interstitial')
        report.update(prefix_bytes=len(raw),prefix_sha256=hashlib.sha256(raw).hexdigest())
        if path.endswith('.npz'):
            need(raw[:4]==b'PK\x03\x04')
            algorithm=struct.unpack_from('<H',raw,8)[0]
            n,m=struct.unpack_from('<HH',raw,26);need(0<n<160 and m<4096)
            data=raw[30+n+m:]
            if algorithm==8:data=zlib.decompressobj(-15).decompress(data,8192)
            need(data[:6]==b'\x93NUMPY')
            descriptor=re.search(rb"'descr'\s*:\s*'([<>|=][fiu][0-9]{1,2})'",data[:400])
            need(descriptor)
            report.update(format='npz_numeric_npy_header',dtype=descriptor[1].decode())
            tail=section(v,int(v['size'])-65536,65536)
            need(tail is not None)
            report.update(tail_sha256=hashlib.sha256(tail).hexdigest())
            i=tail.rfind(b'PK\x05\x06');need(i>=0)
            count,cdsize,start=struct.unpack_from('<HII',tail,i+10)
            if count<65535:
                report.update(entries=count)
                if cdsize<=2000000 and path.startswith(('1-hop','2-hop','3-hop')):
                    index=section(v,start,cdsize);need(index is not None)
                    j=0;found=set()
                    prefix=path.split('/')[-1][:-4].encode()
                    while j<len(index):
                        need(index[j:j+4]==b'PK\x01\x02')
                        fn,ex,cm=struct.unpack_from('<HHH',index,j+28)
                        nme=index[j+46:j+46+fn]
                        match=re.fullmatch(prefix+rb'-([0-9]+)\.npy',nme)
                        if match:found.add(int(match[1]))
                        j+=46+fn+ex+cm
                    report.update(index_all_zero_based=found==set(range(count)),index_bytes=cdsize)
        else:
            need(raw[:2]==b'\x1f\x8b')
            sample=zlib.decompressobj(31).decompress(raw,131072)
            need(len(sample)>512 and sample[257:262]in (b'ustar',bytes(5)))
            j=0;seen=0
            while j+512<=len(sample):
                t=sample[j:j+512]
                try:n=int(t[124:136].strip(b' \x00'),8)
                except ValueError:break
                if t[:100].split(b'\0')[0].endswith(b'.mp3')and n>0:seen+=1
                j+=512+(n+511)//512*512
            report.update(format='gzip_tar',mp3_member_seen=seen>0)
        report.update(status='partial_verified')
    except Exception as e:report.update(status=type(e).__name__,code=getattr(e,'code',None))
    return report
def audio(records):
    todo=[(k,v)for k,v in sorted(records.items())if k.endswith(('.npz','.tar.gz'))]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2)as pool:return list(pool.map(one,todo))

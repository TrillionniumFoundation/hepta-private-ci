"""Acquire only the three named public files. Analyze local committed bytes offline."""
from pathlib import Path
from urllib.request import Request,build_opener,HTTPRedirectHandler
import argparse,hashlib,gzip,io,re,struct,zipfile,time,json
from functools import lru_cache
import guard as G
from calendar_form.contract import require,envelope
S=G.S
DATA={
 'semeion.zip':('https://archive.ics.uci.edu/static/public/178/semeion+handwritten+digit.zip',100000,None),
 'fashion.gz':('https://raw.githubusercontent.com/zalandoresearch/fashion-mnist/b2617bb6d3ffa2e429640350f613e3291e10b141/data/fashion/t10k-images-idx3-ubyte.gz',5000000,'667844f10bb92ae415eddb04e718f3e702547007'),
 'font.h':('https://raw.githubusercontent.com/dhepper/font8x8/8e279d2d864e79128e96188a6b9526cfa3fbfef9/font8x8_basic.h',30000,'125cf165c93f0bcf954d570aa6e3c84d9b6bacf4'),
}


class Static(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError('unexpected redirect')


def fetch(folder):
    G.lock()
    folder.mkdir(exist_ok=True)
    for name,(url,n,blob) in DATA.items():
        dest=folder/name
        require(dest.resolve()==folder.resolve()/name and not dest.exists())
        for attempt in range(3):
            try:
                with build_opener(Static).open(Request(url),timeout=65) as response:
                    require(response.status==200 and response.geturl()==url)
                    data=response.read(n+1)
                    require(0<len(data)<=n)
                break
            except OSError:
                if attempt==2:raise
                time.sleep(2)
        if blob:
            require(hashlib.sha1(b'blob %d\0'%len(data)+data).hexdigest()==blob)
        with dest.open('xb') as f:
            f.write(data)
        print(name,S.h(data),len(data),flush=True)


def verify(folder,write=False):
    lock=G.lock()
    files={}
    for name,(url,n,blob) in DATA.items():
        data=(folder/name).read_bytes()
        require(0<len(data)<=n)
        if blob:
            require(hashlib.sha1(b'blob %d\0'%len(data)+data).hexdigest()==blob)
        files[name]=dict(length=len(data),sha256=S.h(data),url=url)
    return G.E.prior.save('SOURCES',envelope(lock=lock,external_actions=0,files=files),write,G.ROOT)


@lru_cache(None)
def area(n,dim):
    return [[(j,max(0,min((i+1)*n,(j+1)*dim)-max(i*n,j*dim))) for j in range(n)
             if min((i+1)*n,(j+1)*dim)>max(i*n,j*dim)] for i in range(dim)]


def raster(data,n,maximum):
    # Integral area averages into centered 6 by 8 canvas. Quantize nearest half upward.
    require(len(data)==n*n and max(data)<=maximum)
    den=n*n*maximum
    cells=bytearray(64)
    for y,rows in enumerate(area(n,8)):
        for x,cols in enumerate(area(n,6)):
            total=sum(data[a*n+b]*u*v for a,u in rows for b,v in cols)
            cells[y*8+x+1]=(16*total+den//2)//den
    return bytes(cells)


def sem_lines(folder):
    with zipfile.ZipFile(folder/'semeion.zip') as z:
        require(z.getinfo('semeion.data').file_size<3200000)
        rows=z.read('semeion.data').splitlines()
    require(len(rows)==1593)
    return rows


def semeion(folder):
    data=[]
    for line in sem_lines(folder):
        # Do not parse the label vector.
        fields=line.split(None,256)[:256]
        vals=[float(u) for u in fields]
        require(len(vals)==256 and all(v in (0.,1.) for v in vals))
        data.append(raster(bytes(int(v) for v in vals),16,1))
    return data


def labels(folder):
    truth=[]
    for row in sem_lines(folder):
        bits=list(map(int,row.split()[256:]))
        require(len(bits)==10 and bits.count(0)==9 and bits.count(1)==1)
        truth.append(bits.index(1))
    return truth


def fashion(folder):
    with gzip.open(folder/'fashion.gz') as f:
        raw=f.read(7840017)
    require(len(raw)==7840016 and struct.unpack('>4I',raw[:16])==(2051,10000,28,28))
    return [raster(raw[j:j+784],28,255) for j in range(16,len(raw),784)]


def letters(folder):
    entries=[]
    for line in (folder/'font.h').read_text().splitlines():
        vals=re.findall(r'0x([0-9a-fA-F]{2})\b',line.split('//')[0])
        if len(vals)==8:
            entries.append(bytes(int(x,16) for x in vals))
    require(len(entries)==128)
    return [raster(bytes((r>>j)&1 for r in img for j in range(8)),8,1) for img in entries[65:91]]


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',type=Path,required=True)
    a=p.parse_args()
    fetch(a.data)
    verify(a.data)

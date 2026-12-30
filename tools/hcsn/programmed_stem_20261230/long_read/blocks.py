"""Single-writer resumption for the pinned M artifact. Never use while another transfer is active."""
from source import *
def resume(part,dest):
    size,sha=FILES['m']
    if dest.exists():return verify('m',dest)
    check(part.is_file() and not part.is_symlink())
    start=part.stat().st_size
    check(0<start<=size)
    for trial in range(20):
        if start==size:break
        first=max(0,start-65536)
        last=min(start+128*1024*1024,size)-1
        headers={'Accept-Encoding':'identity','Range':f'bytes={first}-{last}'}
        req=Request(BASE+'longmemeval_m_cleaned.json',headers=headers)
        with urlopen(req,timeout=120) as src,part.open('rb') as prev,part.open('ab') as out:
            check(src.status==206 and src.url.startswith('https://'))
            check(src.getheader('Content-Range')==f'bytes {first}-{last}/{size}' and out.tell()==start)
            prev.seek(first)
            check(src.read(start-first)==prev.read(start-first))
            for b in iter(lambda:src.read(1<<20),b''):
                check(out.tell()+len(b)<=last+1)
                out.write(b)
        check(start<part.stat().st_size<=last+1)
        start=part.stat().st_size
        print('M',start,flush=True)
    verify('m',part)
    os.link(part,dest)
    return verify('m',dest)
if __name__=='__main__':print(resume(*map(Path,sys.argv[1:])))

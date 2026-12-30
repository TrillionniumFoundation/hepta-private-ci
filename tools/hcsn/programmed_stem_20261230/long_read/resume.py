"""Single-writer resumption for the pinned M artifact. Never use while another transfer is active."""
from source import *
def resume(part,dest):
    size,sha=FILES['m']
    if dest.exists():return verify('m',dest)
    check(part.is_file() and not part.is_symlink())
    start=part.stat().st_size
    check(0<start<=size)
    if start<size:
        headers={'Accept-Encoding':'identity','Range':'bytes='+str(start)+'-'+str(size-1)}
        req=Request(BASE+'longmemeval_m_cleaned.json',headers=headers)
        with urlopen(req,timeout=120) as src,part.open('ab') as out:
            check(src.status==206 and src.url.startswith('https://'))
            check(src.getheader('Content-Range')==f'bytes {start}-{size-1}/{size}' and out.tell()==start)
            for b in iter(lambda:src.read(1<<20),b''):
                check(out.tell()+len(b)<=size)
                out.write(b)
    verify('m',part)
    os.link(part,dest)
    return verify('m',dest)
if __name__=='__main__':print(resume(*map(Path,sys.argv[1:])))

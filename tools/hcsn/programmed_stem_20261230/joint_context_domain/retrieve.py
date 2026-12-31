"""Recover slow official transfers. Keep only complete editions after validating their markers."""
from pathlib import Path
import urllib.request,time,sys,http.client
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import editions3 as volumes
def recover(out):
    out.mkdir(exist_ok=True)
    failed=[]
    for n in volumes.BOOKS:
        src=out/(str(n)+'.txt')
        if src.exists():
            volumes.book(src.read_bytes())
            continue
        url=f'https://www.gutenberg.org/cache/epub/{n}/pg{n}.txt'
        chunks=bytearray()
        tag=''
        for attempt in range(5):
            try:
                time.sleep(3)
                headers={'Range':f'bytes={len(chunks)}-','If-Range':tag} if chunks and tag else {}
                with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=60) as f:
                    assert f.geturl()==url
                    if f.status==200:
                        chunks.clear()
                        tag=f.headers.get('ETag') or f.headers.get('Last-Modified') or ''
                    else:
                        assert f.status==206 and tag and f.headers['Content-Range'].startswith(f'bytes {len(chunks)}-')
                    print(n,attempt,f.status,len(chunks),f.headers.get('Content-Length'),flush=True)
                    while chunk:=f.read(32768):
                        chunks.extend(chunk)
                        assert len(chunks)<7000000
                volumes.book(bytes(chunks))
                with src.open('xb') as outp:outp.write(chunks)
                print(n,len(chunks),volumes.sha(chunks),flush=True)
                break
            except (OSError,http.client.HTTPException,ValueError) as err:
                print(n,len(chunks),type(err).__name__,flush=True)
        else:
            failed.append(n)
    if failed:raise RuntimeError(failed)
if __name__=='__main__':recover(Path(sys.argv[1]))
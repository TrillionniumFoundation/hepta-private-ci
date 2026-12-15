"""Collect only the scheduled public EURUSD hours. Never call execution or account services."""
import concurrent.futures
import datetime as dt
import hashlib
import json
import lzma
from pathlib import Path
import sys
import urllib.request as web

def fetch(job):
    root,day,h=job
    rel=f'2026/11/{day:02}/{h:02}h_ticks.bi5'
    path=root/rel
    path.parent.mkdir(parents=True,exist_ok=True)
    result=dict(path=rel,errors=[])
    for site in ['www','datafeed']:
        try:
            if path.is_file():
                body=path.read_bytes()
                site='cache'
            else:
                url='https://'+site+'.dukascopy.com/datafeed/EURUSD/'+rel
                with web.urlopen(web.Request(url,headers={'User-Agent':'HeptaResearch/1.0 public historical validation','Accept-Encoding':'identity'}),timeout=15) as f:
                    if f.status!=200: raise ValueError('bad status')
                    body=f.read(4194305)
            if not 0<len(body)<=4194304: raise ValueError('size')
            decoder=lzma.LZMADecompressor(memlimit=134217728)
            buf=decoder.decompress(body,max_length=8388608)
            if not decoder.eof or decoder.unused_data or not buf or len(buf)%20: raise ValueError('format')
            if site!='cache':
                with path.open('xb') as f: f.write(body)
            result.update(source=site,sha256=hashlib.sha256(body).hexdigest(),bytes=len(body),
                          observed=dt.datetime.now(dt.timezone.utc).isoformat())
            break
        except Exception as exc:
            result['errors'].append([site,str(getattr(exc,'code',type(exc).__name__))])
    return result

if __name__=='__main__':
    root=Path(sys.argv[1])
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for row in pool.map(fetch,[(root,d,h) for d in (14,11) for h in range(5,16)]):
            print(json.dumps(row),flush=True)

"""Download only the metadata-locked primary donors; independent of scientific results."""
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,sys,time,urllib.request
from pathlib import Path


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def run(census,cache):
    rows=json.loads(census.read_bytes())['ordered'];cache.mkdir(parents=True,exist_ok=True)
    def get(s):
        url='https://api.brain-map.org/api/v2/well_known_file_download/'+str(s['nwb_file_id']);dest=cache/(str(s['donor'])+'.nwb');meta=cache/(str(s['donor'])+'.download.json')
        if dest.exists() and meta.exists() and sha(dest)==json.loads(meta.read_bytes())['sha256']:return
        errors=[]
        for trial in range(3):
            try:
                temp=dest.with_suffix('.part');dig=hashlib.sha256()
                with urllib.request.urlopen(url,timeout=90) as response,temp.open('wb') as f:
                    while block:=response.read(1<<18):f.write(block);dig.update(block)
                with temp.open('rb') as test:assert test.read(8)==b'\x89HDF\r\n\x1a\n'
                temp.replace(dest);obj=dict(s,url=url,sha256=dig.hexdigest(),bytes=dest.stat().st_size);meta.write_text(json.dumps(obj,indent=2)+'\n');print(s['rank'],s['donor'],obj['bytes'],flush=True);return
            except Exception as e:errors.append(repr(e));time.sleep(1+trial)
        print('failed',s['donor'],errors,flush=True)
    with ThreadPoolExecutor(5) as ex:list(ex.map(get,[s for s in rows if s['role']=='primary']))
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))

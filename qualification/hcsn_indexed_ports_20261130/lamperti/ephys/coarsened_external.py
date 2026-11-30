"""Acquire a prespecified, entirely separate donor set and retain all qualification records."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import time
import urllib.request
import h5py
import numpy as np
from coarsened_data import scan
from force_acquire import BASE,query,extract,pipeline_version


def main():
    ap=argparse.ArgumentParser()
    for k in ['candidates','cache','out','manifest']:ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--start',type=int,default=0)
    ap.add_argument('--limit',type=int,default=24)
    ap.add_argument('--workers',type=int,default=4)
    ap.add_argument('--history',action='store_true')
    ap.add_argument('--count-mode',action='store_true')
    a=ap.parse_args();a.cache.mkdir(exist_ok=True)
    ordered=json.loads(a.candidates.read_text())['ordered'][a.start:]
    def obtain(item):
        donor=item['donor'];spec=item['specimen'];saved=a.cache/(str(donor)+'.json')
        if saved.is_file():return json.loads(saved.read_text())
        rec=dict(item);output=None
        for it in range(3):
            try:
                inf=query(spec);rec['nwb_file_id']=inf['id'];rec['url']=BASE+inf['download_link']
                with tempfile.TemporaryDirectory(dir=a.cache) as tmp:
                    dest=Path(tmp)/'sweep.nwb'
                    with urllib.request.urlopen(rec['url'],timeout=120) as stream,dest.open('wb') as f:
                        while buf:=stream.read(1<<20):f.write(buf)
                    with dest.open('rb') as f:rec['sha256']=hashlib.file_digest(f,'sha256').hexdigest()
                    rec['bytes']=dest.stat().st_size
                    meta,_=extract(dest);rec.update(meta)
                    if meta['eligible']:
                        rows=[];freq=np.zeros(3,int)
                        with h5py.File(dest) as h:
                            ver=pipeline_version(h)
                            for s in meta['sweeps']:
                                if a.count_mode:
                                    from count_data import count_scan
                                    rr,ff=count_scan(h,s,ver)
                                else:rr,ff=scan(h,s,ver,history=a.history)
                                rows.extend(rr);freq+=ff
                        if rows:
                            output=dict(specimen=spec,nwb_sha256=rec['sha256'],rows=rows)
                            output['count_totals' if a.count_mode else 'prefix_hits']=freq.tolist()
                        else:rec.update(eligible=False,reason='no eligible causal landmark')
                    break
            except (OSError,ValueError,KeyError,AssertionError) as exc:
                if it==2:rec.update(eligible=False,reason=type(exc).__name__+': '+str(exc)[:160])
                else:time.sleep(1+it)
        entry=dict(record=rec,data=output)
        saved.write_text(json.dumps(entry,separators=(',',':'),allow_nan=False)+'\n')
        return entry
    obtained={};receipt=[]
    with ThreadPoolExecutor(a.workers) as ex:
        for off in range(0,len(ordered),4):
            for result in ex.map(obtain,ordered[off:off+4]):
                rec=result['record'];use=result['data'] is not None and len(obtained)<a.limit
                receipt.append(dict(rec,selected=use))
                if use:obtained[str(rec['donor'])]=result['data']
            print('inspected',len(receipt),'qualified selected',len(obtained),flush=True)
            if len(obtained)>=a.limit:break
    a.out.write_text(json.dumps(obtained,separators=(',',':'),allow_nan=False)+'\n')
    a.manifest.write_text(json.dumps(dict(records=receipt,selected=len(obtained)),separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()

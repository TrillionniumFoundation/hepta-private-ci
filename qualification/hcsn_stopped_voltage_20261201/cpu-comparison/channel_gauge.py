"""Re-evaluate sealed physical WikiText wall deployments under separately ablated financial coordinates."""
import argparse
import copy
import hashlib
import gzip
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

import numpy as np

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        while b:=f.read(1024*1024):h.update(b)
    return h.hexdigest()

def read(path):return json.loads(path.read_bytes())

def run(root,expected,dest):
    sys.path.insert(0,str(root/'tree/scale'))
    from scale import Port,binary_decode
    table=read(root/'prices.json');ports={}
    for tag,eq,cr in [('both',True,True),('equity',True,False),('credit',False,True),('floor',False,False)]:
        alt=copy.deepcopy(table)
        if not eq:
            for key in ['equity','equity_slope' if 'equity_slope' in alt else 'slope']:alt[key]=[0.]*len(alt['knots'])
        if not cr:
            for key in ['credit','credit_slope']:alt[key]=[0.]*len(alt['knots'])
        ports[tag]=Port(alt)
    rec=read(root/'legacy/scale/kaggle-input.json')['test'];name=rec['file'];url='https://www.kaggle.com/api/v1/datasets/download/rohitgr/wikitext/'+name.replace('/','%2F')+'?datasetVersionNumber=1'
    cached=expected.parent/'wiki-test-raw.gz'
    if cached.exists():raw=gzip.decompress(cached.read_bytes())
    else:
        with urllib.request.urlopen(url,timeout=80) as f:raw=f.read()
    if raw.startswith(b'PK'):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:raw=z.read(next(n for n in z.namelist() if n.endswith('wiki.test.raw')))
    assert hashlib.sha256(raw).hexdigest()==rec['raw_sha256'];test=b''.join(l if l.strip() else b'\n' for l in raw.splitlines(keepends=True));assert hashlib.sha256(test).hexdigest()==rec['target_sha256'];targets=np.lib.stride_tricks.sliding_window_view(np.frombuffer(test,dtype='u1'),22)[::21,1:].ravel()
    comparison=read(expected)['results'];out={};exe=root/'contexts'
    with tempfile.TemporaryDirectory(dir=dest.parent) as td:
        temp=Path(td);testfile=temp/'test.bin';testfile.write_bytes(test);ixfile=temp/'test.idx'
        for seed in [38071,38113,38287]:
            d=root/'direct'/str(seed)/'deployment';m=read(d/'manifest.json');step=m['rung'];ref=comparison[f'{seed}/{step}'];n=m['row_count']
            assert all(sha(d/k)==h for k,h in m['files'].items()) and sha(root/'prices.json')==m['files']['prices.json']
            subprocess.run([str(exe),'index',str(testfile),str(d/'keys'),str(ixfile)],check=True,stdout=subprocess.DEVNULL)
            ix=np.fromfile(ixfile,dtype='<u4');assert len(ix)==len(targets)==1289106;group=np.argsort(ix,kind='stable');ordered=ix[group];limits=np.searchsorted(ordered,np.arange(0,n+256,256));counts={k:dict(weight_sum=0.,frozen_sum=0.,recompiled_zeros=0,frozen_zeros=0,mean_wall_difference=0.,max_wall_difference=0.,clamped=0,different_walls=0,max_recompiled_leaf_error=0.) for k in ports}
            source=ports['both'];mm=np.memmap(d/'walls.bin',mode='r',dtype='<f8',shape=(n,255))
            for block,start in enumerate(range(0,n,256)):
                wall=mm[start:start+256];q=source.prob(wall);reference=binary_decode(q)
                pos=group[limits[block]:limits[block+1]];local=(ix[pos]-start,targets[pos])
                for tag,port in ports.items():
                    altwall=np.minimum(port.walls(np.clip(q,port.domain[0],np.nextafter(1.,0.))),np.nextafter(1.,0.))
                    comp=binary_decode(port.prob(altwall));fixed=binary_decode(port.prob(wall));result=counts[tag]
                    assert np.isfinite(altwall).all() and np.isfinite(comp).all() and np.isfinite(fixed).all()
                    for values,valuekey,zerokey in [(comp[local],'weight_sum','recompiled_zeros'),(fixed[local],'frozen_sum','frozen_zeros')]:
                        assert np.all(values>=0);z=values>0;result[zerokey]+=int((~z).sum());result[valuekey]+=float(-np.log2(values[z]).sum())
                    dw=np.abs(altwall-wall);result['mean_wall_difference']+=float(dw.sum());result['max_wall_difference']=max(result['max_wall_difference'],float(dw.max()));result['different_walls']+=int((dw>1e-8).sum());result['clamped']+=int((q<port.domain[0]).sum());result['max_recompiled_leaf_error']=max(result['max_recompiled_leaf_error'],float(np.abs(comp-reference).max()))
            del mm
            for tag,v in counts.items():
                a,b=v.pop('weight_sum'),v.pop('frozen_sum');v['recompiled_bpb']=a/len(targets) if not v['recompiled_zeros'] else None;v['frozen_bpb']=b/len(targets) if not v['frozen_zeros'] else None;v['mean_wall_difference']/=n*255
            assert abs(counts['both']['frozen_bpb']-ref['scores']['test']['physical_bpb'])<1e-10
            out[seed]=dict(step=step,price_sha256=m['files']['prices.json'],original_deployment_walls_sha256=m['files']['walls.bin'],wall_count=n*255,ordinary_count_bpb=ref['scores']['test']['count_bpb'],targets=len(targets),arms=counts)
            dest.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(seed,[(k,z['recompiled_bpb'],z['frozen_bpb']) for k,z in counts.items()],flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser()
    for k in ['root','expected','dest']:a.add_argument(k,type=Path)
    run(**vars(a.parse_args()))

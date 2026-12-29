"""One fresh Python process per exported file. CPU-only and no network."""
import argparse
import json
import math
from pathlib import Path
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from inputs import ARTIFACTS,HERE,N,TOL,cases,check,digest,load,offsets,split
from reader import export,Reader,rss_now,sha
from solver import CAP_BYTES,SLOT,HEADER_BYTES


def child(file,expected,cache,probe):
    before=rss_now()
    with Reader(file,expected) as p:
        result=dict(sha256=p.sha256,profile=p.profile,mode=p.mode,norm=p.norm,
                    process_before=before,**p.memory())
        if probe:
            row=cases()[N-1]
            scores=p.predict(row)
            actual=np.array(scores['ACT']+scores['LEARN'])
            result['process_after_one']=rss_now()
            result['peak_after_one']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
            result['one']=actual.tolist()
        if cache:
            x=split(cases())
            h,_=load(p.profile,cache)
            result['scores']={k:digest(p.score(x[k],h[k])) for k in x}
            if probe:
                target=h['edits'][-1].astype(float)@p.base.astype(float).T+offsets()[-1]
                error=float(abs(actual-target).max())
                check(error<=TOL,'singleton vs original target')
                result['single_peak']=error
    return result


def run(directory,cache):
    records={}
    with TemporaryDirectory(dir=HERE) as scratch:
        for size in ARTIFACTS:
            meta=json.loads((directory/(size+'.json')).read_bytes())
            for file,expected in meta['source'].items():
                check(sha((HERE/file).read_bytes())==expected,'implementation identity')
            records[size]={}
            for key,info in meta['paths'].items():
                path=Path(scratch)/(size+'-'+key+'.bin')
                item=export(size,key,path,directory)
                cmd=[sys.executable,'-B',str(HERE/'reopen.py'),'--child',str(path),item['sha256']]
                if cache:
                    cmd+=['--cache',str(cache)]
                    if key in ('local1_160','hybrid4_128'):
                        cmd+=['--probe']
                row=json.loads(subprocess.check_output(cmd))
                check(row['sha256']==info['file_sha256'] and row['profile']==size
                      and row['norm']==info['joint_norm'] and row['occupied']==info['local']
                      and row['capacity']==info['capacity'] and row['file_bytes']==info['file_bytes'],
                      'reopened identity')
                if cache:
                    check(row.pop('scores')==info['scores'],'reopened scores')
                    row['score_groups_verified']=len(info['scores'])
                if key.endswith('_equal'):
                    check(row['file_bytes']<=CAP_BYTES<row['file_bytes']+SLOT.itemsize,'equal bytes')
                records[size][key]=row
    return records


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('directory',type=Path,nargs='?')
    ap.add_argument('--child',nargs=2)
    ap.add_argument('--cache',type=Path)
    ap.add_argument('--probe',action='store_true')
    args=ap.parse_args()
    result=child(Path(args.child[0]),args.child[1],args.cache,args.probe) if args.child else run(
           args.directory,args.cache)
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))

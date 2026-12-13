from pathlib import Path
import sys,datetime as dt,statistics,csv,hashlib,subprocess as sp,json,zlib,base64
p=Path(__file__).resolve().parent
ref='ea702d75cc2258d9d7dd35ca8e5e2539d71f3140'
paths={'colab':'realAWSCloudwatch','kaggle':'realKnownCause'}
def git(*args):return sp.check_output(['git','-C',sys.argv[1],*args])
meta={}
for host,name in paths.items():
 src={}
 for line in git('ls-tree',ref+':data/'+name).decode().splitlines():
    _,_,oid,fn=line.split()
    if fn.startswith('rogue_agent'):continue
    raw=git('show',ref+':data/'+name+'/'+fn)
    assert hashlib.sha1(b'blob '+str(len(raw)).encode()+bytes(1)+raw).hexdigest()==oid
    by={}
    for ts,v in list(csv.reader(raw.decode().splitlines()))[1:]:
        stamp=dt.datetime.fromisoformat(ts)
        k=stamp.toordinal()*24+stamp.hour;by.setdefault(k,[]).append(float(v))
    x={k-min(by):statistics.mean(v) for k,v in by.items()}
    scale=max(abs(v)for k,v in x.items()if k<72)*3 or 1.
    src[fn]=[[k,round(20000*v/scale)]for k,v in sorted(x.items())]
    meta[fn]=[oid,len(x),scale]
 assert len(src)==(17 if host=='colab' else 5)
 buf=json.dumps(src,sort_keys=True,separators=(',',':')).encode()
 (p/(host+'.json')).write_bytes(buf)
 code=(p/'model.py').read_text()+'\nPath("result.json").write_bytes(run(json.loads(zlib.decompress(base64.b64decode('+repr(base64.b64encode(zlib.compress(buf,9)))+')))))\n'
 assert len(code.encode())<262144
 (p.parent/'cloud'/(host+'.py')).write_text(code)
 print(host,len(code))
(p/'meta.json').write_text(json.dumps(meta,indent=2))

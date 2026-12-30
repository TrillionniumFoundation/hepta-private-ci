"""Project the frozen public archive into multilingual views. Do not publish derived texts."""
import gzip,hashlib,json,sys,tarfile
from pathlib import Path
ARCHIVE='4cba5faa11c71437928e17cb1b9b3d8b8e727e7ea363a3a9a8045e19c0491577'
LANG={'en-US':'dev','zh-CN':'dev','zh-TW':'test'}
SIX=('alarm_query','alarm_set','alarm_remove','calendar_query','calendar_set','calendar_remove')

def extract(archive):
    if hashlib.sha256(Path(archive).read_bytes()).hexdigest()!=ARCHIVE:
        raise ValueError('archive digest')
    out={}
    info={'source':ARCHIVE,'views':{}}
    common={}
    with tarfile.open(archive,'r:gz') as f:
        for item in f:
            loc=Path(item.name).stem
            if loc not in LANG or item.name!='1.1/data/'+loc+'.jsonl' or not item.isfile():
                continue
            internal={}
            for line in f.extractfile(item):
                r=json.loads(line)
                part=r['partition']
                k=str(r['id'])
                if r['locale']!=loc or k in internal:
                    raise ValueError('mismatched row')
                internal[k]=(part,r['intent'])
                if part in ('train',LANG[loc]):
                    key=loc+'-'+part
                    out.setdefault(key,[]).append([k,r['utt'],r['intent'],r['annot_utt'] if r['intent'] in SIX else None])
            if common and common!=internal:
                raise ValueError('inconsistent translations')
            common=internal
    if len(out)!=6:
        raise ValueError('missing views')
    for k,v in out.items():
        raw=json.dumps(sorted(v),ensure_ascii=False,separators=(',',':')).encode()
        info['views'][k]=dict(n=len(v),sha256=hashlib.sha256(raw).hexdigest())
        out[k]=gzip.compress(raw,mtime=0)
    return out,info

if __name__=='__main__':
    data,info=extract(sys.argv[1])
    for k,b in data.items():
        with (Path(sys.argv[2])/(k+'.gz')).open('xb') as dest:
            dest.write(b)
    print(json.dumps(info,sort_keys=True,indent=1))
